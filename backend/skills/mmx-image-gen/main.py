#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MiniMax Image Generation 客户端
功能：调用文生图/图生图 API -> 直接下载结果图片到本地
"""

import argparse
import base64
import json
import os
import sys
import requests

API_PATH = "/v1/image_generation"
DEFAULT_TIMEOUT = 60

SUPPORTED_MODELS = ["image-01", "image-01-live"]
SUPPORTED_ASPECT_RATIOS = ["1:1", "16:9", "4:3", "3:2", "2:3", "3:4", "9:16", "21:9"]
SUPPORTED_STYLE_TYPES = ["漫画", "元气", "中世纪", "水彩"]
SUPPORTED_RESPONSE_FORMATS = ["url", "base64"]


# ============= 工具函数 =============

def image_to_base64_data_uri(file_path: str) -> str:
    """将本地图片转为 data URI 格式的 base64 字符串"""
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")

    file_size = os.path.getsize(file_path)
    if file_size > 10 * 1024 * 1024:
        raise ValueError(f"图片大小超过 10MB: {file_path} ({file_size / 1024 / 1024:.1f}MB)")

    ext = os.path.splitext(file_path.lower())[1]
    mime_map = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
    }
    mime_type = mime_map.get(ext, 'image/jpeg')

    with open(file_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"


def is_url(s: str) -> bool:
    """判断字符串是否为有效 URL"""
    return s.strip().startswith("http://") or s.strip().startswith("https://")


def is_data_uri(s: str) -> bool:
    """判断字符串是否为 Data URI"""
    return s.strip().startswith("data:")


def download_image(img_url: str, save_path: str) -> bool:
    """下载图片到指定路径"""
    try:
        resp = requests.get(img_url, stream=True, timeout=30)
        resp.raise_for_status()
        with open(save_path, 'wb') as f:
            for chunk in resp.iter_content(chunk_size=8192):
                if chunk:
                    f.write(chunk)
        print(f"✓ 图片已保存: {save_path}")
        return True
    except Exception as e:
        print(f"✗ 下载失败 ({img_url}): {e}")
        return False


def resolve_output_path(output_file: str, index: int, total: int) -> str:
    """根据 output_file 是文件还是目录，返回实际保存路径"""
    output_file = os.path.abspath(output_file)

    if os.path.isdir(output_file):
        # 是目录：按序号命名
        return os.path.join(output_file, f"{index}.png")

    # 是文件：
    # - 单图：直接用文件名
    # - 多图：在文件名中插入 _0, _1, ...
    if total == 1:
        return output_file

    # 分离文件名和扩展名
    base, ext = os.path.splitext(output_file)
    return f"{base}_{index}{ext}"


# ============= API 调用 =============

def generate_image(
    apiBase: str,
    apiKey: str,
    prompt: str,
    model: str = "image-01",
    aspect_ratio: str = "1:1",
    response_format: str = "url",
    n: int = 1,
    reference_image: str = None,
    style_type: str = None,
    style_weight: float = 0.8,
    prompt_optimizer: bool = False,
    aigc_watermark: bool = False,
    seed: int = None,
) -> dict:
    """调用 MiniMax 图像生成 API，返回响应 JSON"""
    url = f"{apiBase.rstrip('/')}{API_PATH}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {apiKey}"
    }

    payload = {
        "model": model,
        "prompt": prompt,
        "aspect_ratio": aspect_ratio,
        "response_format": response_format,
        "n": n,
    }

    if prompt_optimizer:
        payload["prompt_optimizer"] = True

    if aigc_watermark:
        payload["aigc_watermark"] = True

    if seed is not None:
        payload["seed"] = seed

    # 图生图：处理参考图
    if reference_image:
        ref_str = reference_image.strip()

        # 决定 image_file 的值
        if is_url(ref_str):
            image_file = ref_str
        elif is_data_uri(ref_str):
            image_file = ref_str
        else:
            # 本地文件 -> base64
            print(f"🖼️  正在加载参考图: {reference_image}")
            image_file = image_to_base64_data_uri(ref_str)
            size_kb = len(image_file) // 1024
            print(f"  ✓ 已转为 base64 ({size_kb}KB)")

        payload["subject_reference"] = [
            {
                "type": "character",
                "image_file": image_file
            }
        ]

    # 画风：仅 image-01-live 支持
    if model == "image-01-live" and style_type:
        payload["style"] = {
            "style_type": style_type,
            "style_weight": style_weight
        }

    resp = requests.post(url, headers=headers, json=payload, timeout=DEFAULT_TIMEOUT)
    resp.raise_for_status()
    return resp.json()


def handle_response(resp_data: dict, output_file: str) -> list:
    """处理 API 响应，下载图片并保存"""
    base_resp = resp_data.get("base_resp", {})
    status_code = base_resp.get("status_code", 0)

    if status_code != 0:
        msg = base_resp.get("status_msg", "未知错误")
        error_hints = {
            1002: "触发限流，请稍后再试",
            1004: "账号鉴权失败，请检查 API-Key",
            1008: "账号余额不足",
            1026: "图片描述涉及敏感内容",
            2013: "传入参数异常，请检查入参",
            2049: "无效的 API Key",
        }
        hint = error_hints.get(status_code, "")
        raise RuntimeError(f"API 错误 [{status_code}] {msg} {hint}")

    data = resp_data.get("data", {})
    metadata = resp_data.get("metadata", {})

    # 取图片列表（url 或 base64）
    image_urls = data.get("image_urls", [])
    image_base64s = data.get("image_base64", [])

    if image_urls:
        images = image_urls
    elif image_base64s:
        images = image_base64s
    else:
        raise RuntimeError("API 返回结果中没有任何图片数据")

    total = len(images)
    print(f"\n📥 共 {total} 张图片，开始保存...")

    saved_paths = []
    for i, img_content in enumerate(images):
        save_path = resolve_output_path(output_file, i, total)

        # 确保目录存在
        save_dir = os.path.dirname(save_path)
        if save_dir:
            os.makedirs(save_dir, exist_ok=True)

        if is_url(img_content):
            ok = download_image(img_content, save_path)
        else:
            # base64 -> 直接写入文件
            try:
                # 去掉 data:...;base64, 前缀（如果有）
                b64_data = img_content
                if "," in b64_data:
                    b64_data = b64_data.split(",", 1)[1]
                img_bytes = base64.b64decode(b64_data)
                with open(save_path, "wb") as f:
                    f.write(img_bytes)
                print(f"✓ 图片已保存: {save_path}")
                ok = True
            except Exception as e:
                print(f"✗ 保存失败: {save_path} - {e}")
                ok = False

        if ok:
            saved_paths.append(save_path)

    # 元信息
    success_count = metadata.get("success_count", len(saved_paths))
    failed_count = metadata.get("failed_count", 0)

    return saved_paths, success_count, failed_count


# ============= 主流程 =============

def main():
    parser = argparse.ArgumentParser(
        description="MiniMax 文生图 / 图生图客户端",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 文生图
  python main.py --apiKey KEY --prompt "威尼斯海滩" --output_file ./beach.png --aspect_ratio 16:9 --n 3

  # 图生图（本地参考图）
  python main.py --apiKey KEY --prompt "赛博朋克风格" --output_file ./result.png --reference_image ./photo.jpg

  # 带画风（图生图 + image-01-live）
  python main.py --apiKey KEY --prompt "一位骑士" --output_file ./knight.png --model image-01-live --style_type "中世纪"
        """
    )

    # 必填参数（SKILL.md 中 prompt 和 output_file 为必填）
    parser.add_argument("--apiKey", type=str, required=True,
                        help="API 密钥（Bearer Token）")
    parser.add_argument("--apiBase", type=str,
                        default="https://api.minimaxi.com",
                        help="API 服务基础地址（默认: https://api.minimaxi.com）")
    parser.add_argument("--prompt", type=str, required=True,
                        help="生图提示词（最多 1500 字符）")
    parser.add_argument("--output_file", type=str, required=True,
                        help="保存路径（文件或目录）")

    # 可选参数
    parser.add_argument("--model", type=str, default="image-01",
                        choices=SUPPORTED_MODELS,
                        help="模型（默认: image-01）")
    parser.add_argument("--aspect_ratio", type=str, default="1:1",
                        choices=SUPPORTED_ASPECT_RATIOS,
                        help="宽高比（默认: 1:1）")
    parser.add_argument("--response_format", type=str, default="url",
                        choices=SUPPORTED_RESPONSE_FORMATS,
                        help="返回格式（默认: url）")
    parser.add_argument("--n", type=int, default=1,
                        help="生成数量 1-9（默认: 1）")

    parser.add_argument("--reference_image", type=str, default=None,
                        help="参考图路径（本地文件或 URL），支持图生图")
    parser.add_argument("--style_type", type=str, default=None,
                        choices=SUPPORTED_STYLE_TYPES,
                        help="画风类型：漫画/元气/中世纪/水彩（仅 image-01-live）")
    parser.add_argument("--style_weight", type=float, default=0.8,
                        help="画风权重 0 < w <= 1（默认: 0.8）")
    parser.add_argument("--prompt_optimizer", action="store_true",
                        help="开启 prompt 自动优化")
    parser.add_argument("--aigc_watermark", action="store_true",
                        help="添加 AIGC 水印")
    parser.add_argument("--seed", type=int, default=None,
                        help="随机种子（用于复现）")

    args = parser.parse_args()

    # 参数校验
    if args.style_type and args.model != "image-01-live":
        print("⚠  画风参数 style_type 仅在 model=image-01-live 时生效，已忽略")

    if args.n < 1 or args.n > 9:
        print("✗ n 必须介于 1-9")
        sys.exit(1)

    if args.style_weight <= 0 or args.style_weight > 1:
        print("✗ style_weight 必须在 (0, 1] 范围内")
        sys.exit(1)

    # 打印配置
    print("=" * 60)
    print("🚀 MiniMax 生图任务")
    print(f"📌 模型: {args.model} | 比例: {args.aspect_ratio} | 数量: {args.n}")
    print(f"📝 提示词: {args.prompt[:60]}{'...' if len(args.prompt) > 60 else ''}")
    print(f"📁 保存路径: {os.path.abspath(args.output_file)}")
    if args.reference_image:
        print(f"🖼️  参考图: {args.reference_image}")
    if args.style_type:
        print(f"🎨 画风: {args.style_type} (权重 {args.style_weight})")
    print("=" * 60)

    try:
        resp_data = generate_image(
            apiBase=args.apiBase,
            apiKey=args.apiKey,
            prompt=args.prompt,
            model=args.model,
            aspect_ratio=args.aspect_ratio,
            response_format=args.response_format,
            n=args.n,
            reference_image=args.reference_image,
            style_type=args.style_type if args.model == "image-01-live" else None,
            style_weight=args.style_weight,
            prompt_optimizer=args.prompt_optimizer,
            aigc_watermark=args.aigc_watermark,
            seed=args.seed,
        )

        saved_paths, success_count, failed_count = handle_response(resp_data, args.output_file)

        print("\n" + "=" * 60)
        print(f"🎉 完成！成功 {success_count} 张，失败 {failed_count} 张")
        print("📁 保存路径:")
        for p in saved_paths:
            print(f"   {p}")
        print("=" * 60)

    except KeyboardInterrupt:
        print("\n\n⚠  用户中断")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ 任务失败: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
