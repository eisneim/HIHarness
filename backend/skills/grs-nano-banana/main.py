#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
nano-banana 图片生成客户端
功能：调用生图API -> 轮询任务状态 -> 下载结果图片到本地目录
特点：无需 webhook，纯本地轮询，支持多参数配置，健壮的错误处理
"""

import argparse
import os
import sys
import time
import requests
from urllib.parse import urlparse
from typing import List, Dict, Any
import base64

# ============= 配置常量 =============
API_GENERATE_PATH = "/v1/draw/nano-banana"
API_RESULT_PATH = "/v1/draw/result"
DEFAULT_POLL_INTERVAL = 2  # 轮询间隔(秒)
DEFAULT_MAX_WAIT = 240     # 最大等待时间(秒)
SUPPORTED_MODELS = [
    "nano-banana-fast", "nano-banana", "nano-banana-pro", "nano-banana-2",
    "nano-banana-pro-vt", "nano-banana-pro-cl",
    "nano-banana-pro-vip", "nano-banana-pro-4k-vip"
]
SUPPORTED_ASPECT_RATIOS = [
    "auto", "1:1", "16:9", "9:16", "4:3", "3:4",
    "3:2", "2:3", "5:4", "4:5", "21:9"
]
SUPPORTED_IMAGE_SIZES = ["1K", "2K", "4K"]


# ============= 工具函数 =============
def validate_url(url: str) -> bool:
    """简单校验URL格式（不验证可达性）"""
    try:
        result = urlparse(url.strip())
        return all([result.scheme, result.netloc])
    except Exception:
        return False

def image_to_base64_data_uri(file_path: str) -> str:
    """将本地图片转为 data URI 格式的 base64 字符串"""
    ext = os.path.splitext(file_path.lower())[1]
    mime_map = {
        '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
        '.png': 'image/png', '.gif': 'image/gif',
        '.webp': 'image/webp', '.bmp': 'image/bmp'
    }
    mime_type = mime_map.get(ext, 'image/jpeg')  # 默认 jpeg
    
    if not os.path.isfile(file_path):
        raise FileNotFoundError(f"文件不存在: {file_path}")
    
    with open(file_path, "rb") as f:
        encoded = base64.b64encode(f.read()).decode("utf-8")
    return f"data:{mime_type};base64,{encoded}"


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
        print(f"✗ 下载失败 ({img_url}): {str(e)}")
        return False


# ============= API 调用函数 =============
def submit_generation_task(
    apiBase: str,
    apiKey: str,
    params: Dict[str, Any]
) -> str:
    """提交生图任务，返回任务ID"""
    url = f"{apiBase.rstrip('/')}{API_GENERATE_PATH}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {apiKey}"
    }
    
    # 构建请求体（仅包含有效参数）
    payload = {
        "model": params["model"],
        "prompt": params["prompt"],
        "webHook": "-1",  # 关键：触发立即返回任务ID
        "shutProgress": params.get("shut_progress", False)
    }
    
    # 有条件添加可选参数
    if params.get("aspect_ratio") and params["aspect_ratio"] != "auto":
        payload["aspectRatio"] = params["aspect_ratio"]
    if params.get("image_size") and params["image_size"] != "1K":
        payload["imageSize"] = params["image_size"]
    
    # 处理参考图（清理空格，过滤无效项）
    if params.get("urls"):
        cleaned_urls = [
            u.strip() for u in params["urls"]
            if u.strip() and (u.strip().startswith("http") or u.strip().startswith("data:"))
        ]
        if cleaned_urls:
            payload["urls"] = cleaned_urls
            print(f"ℹ 已添加 {len(cleaned_urls)} 个参考图/图生图输入")
    
    try:
        resp = requests.post(url, headers=headers, json=payload, timeout=15)
        resp.raise_for_status()
        result = resp.json()
        
        if result.get("code") != 0:
            msg = result.get("msg", "未知错误")
            raise ValueError(f"API返回错误: {msg}")
        
        task_id = result["data"].get("id")
        if not task_id:
            raise ValueError("未获取到有效任务ID")
        return task_id
    except requests.RequestException as e:
        raise RuntimeError(f"提交任务请求失败: {str(e)}")
    except Exception as e:
        raise RuntimeError(f"提交任务解析失败: {str(e)}")


def poll_task_result(
    apiBase: str,
    apiKey: str,
    task_id: str,
    max_wait: int = DEFAULT_MAX_WAIT,
    poll_interval: int = DEFAULT_POLL_INTERVAL
) -> Dict[str, Any]:
    """轮询任务结果，返回最终结果数据"""
    url = f"{apiBase.rstrip('/')}{API_RESULT_PATH}"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {apiKey}"
    }
    start_time = time.time()
    
    while True:
        elapsed = int(time.time() - start_time)
        if elapsed > max_wait:
            raise TimeoutError(f"任务轮询超时（>{max_wait}秒），任务ID: {task_id}")
        
        try:
            resp = requests.post(
                url,
                headers=headers,
                json={"id": task_id},
                timeout=10
            )
            resp.raise_for_status()
            result = resp.json()
            
            # 处理API返回状态码
            if result.get("code") == -22:
                raise ValueError(f"任务不存在（可能已过期或ID错误）: {task_id}")
            if result.get("code") != 0:
                raise ValueError(f"查询任务失败: {result.get('msg', '未知错误')}")
            
            data = result.get("data", {})
            status = data.get("status", "unknown")
            progress = data.get("progress", 0)
            
            # 状态处理
            if status == "succeeded":
                print(f"\n✓ 任务完成! (耗时: {elapsed}秒)")
                return data
            elif status == "failed":
                reason = data.get("failure_reason", "未知原因")
                error_detail = data.get("error", "")
                raise RuntimeError(f"任务失败: {reason} | 详情: {error_detail}")
            elif status == "running":
                print(f"[{elapsed}s] 生成中... 进度: {progress}%", end="\r", flush=True)
            else:
                print(f"[{elapsed}s] 状态: {status} (进度: {progress}%)", end="\r", flush=True)
            
            time.sleep(poll_interval)
        
        except requests.RequestException as e:
            print(f"\n⚠ 轮询请求异常（将重试）: {str(e)}")
            time.sleep(poll_interval)


# ============= 主流程 =============
def main():
    parser = argparse.ArgumentParser(
        description="nano-banana 生图API客户端（本地轮询模式）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 基础用法（生成图片是PNG格式）
  python nb_image_gen.py \\
    --apiKey YOUR_API_KEY --prompt "一只在樱花树下的柴犬" \\
    --output-file ./cat.png

  # 高级用法（指定模型、比例、参考图）
  python nb_image_gen.py \\
    --apiKey YOUR_API_KEY --prompt "赛博朋克城市夜景" \\
    --model nano-banana-pro --aspect-ratio 16:9 \\
    --image-size 2K --ref-images ./ref.jpg \\
    --output-file ./cat.png --max-wait 900
        """
    )
    
    # 必填参数
    parser.add_argument("--apiBase", type=str, default="https://grsai.dakka.com.cn",
                        help="API 服务基础地址（例如: https://grsai.dakka.com.cn）")
    parser.add_argument("--apiKey", type=str, required=True,
                        help="API 密钥（Bearer Token）")
    parser.add_argument("--prompt", type=str, required=True,
                        help="生图提示词（中文/英文）")
    parser.add_argument("--output-file", type=str, required=True,
                    help="生成的图片保存路径（含文件名，如 ./result.png）")
    
    # 模型与生成参数
    parser.add_argument("--model", type=str, default="nano-banana-fast",
                        choices=SUPPORTED_MODELS,
                        help=f"生图模型（默认: nano-banana-fast）")
    parser.add_argument("--aspect-ratio", type=str, default="auto",
                        choices=SUPPORTED_ASPECT_RATIOS,
                        help="输出图片比例（默认: auto）")
    parser.add_argument("--image-size", type=str, default="2K",
                        choices=SUPPORTED_IMAGE_SIZES,
                        help="输出图片尺寸（注意：部分模型有尺寸限制）")
    parser.add_argument("--ref-images", type=str, nargs="*", default=[],
                    help="参考图本地路径（支持 jpg/png/gif），自动转 base64 上传。示例: --ref-images a.jpg b.png")
    parser.add_argument("--shut-progress", action="store_true",
                        help="关闭进度流（本地轮询模式下通常不需要）")
    
    # 轮询控制
    parser.add_argument("--max-wait", type=int, default=DEFAULT_MAX_WAIT,
                        help=f"最大等待时间(秒)，默认 {DEFAULT_MAX_WAIT}")
    parser.add_argument("--poll-interval", type=int, default=DEFAULT_POLL_INTERVAL,
                        help=f"轮询间隔(秒)，默认 {DEFAULT_POLL_INTERVAL}")
    
    args = parser.parse_args()
    
    # 验证并创建输出目录
    output_file_abs = os.path.abspath(args.output_file)
    output_dir = os.path.dirname(output_file_abs)
    if output_dir:  # 非当前目录
        try:
            os.makedirs(output_dir, exist_ok=True)
            if not os.access(output_dir, os.W_OK):
                raise PermissionError(f"无写入权限: {output_dir}")
        except Exception as e:
            print(f"✗ 输出路径错误: {str(e)}")
            sys.exit(1)
    else:  # 当前目录
        if not os.access(".", os.W_OK):
            print("✗ 当前目录无写入权限")
            sys.exit(1)
    print(f"📁 保存文件: {output_file_abs}")  # 同时更新此处提示
    
    # 构建参数字典
    params = {
        "model": args.model,
        "prompt": args.prompt,
        "aspect_ratio": args.aspect_ratio,
        "image_size": args.image_size,
        "urls": None,
        "shut_progress": args.shut_progress
    }
    
    # 验证参考图
    if args.ref_images:
        print(f"🖼️  正在加载 {len(args.ref_images)} 张参考图...")
        base64_refs = []
        for img_path in args.ref_images:
            try:
                b64_str = image_to_base64_data_uri(img_path)
                base64_refs.append(b64_str)
                # 显示大小（简化版）
                size_kb = len(b64_str) // 1370  # 粗略估算
                print(f"  ✓ {os.path.basename(img_path)} ({size_kb}KB)")
            except Exception as e:
                print(f"✗ 参考图加载失败 ({img_path}): {str(e)}")
                sys.exit(1)
        params["urls"] = base64_refs  # 关键：覆盖原 urls 字段
        print(f"ℹ 已转换为 base64 参考图（总大小约 {sum(len(s) for s in base64_refs)//1024}KB）")
    else:
        params["urls"] = []  # 确保为空列表
    
    print("=" * 60)
    print("🚀 开始生图任务")
    print(f"📌 模型: {args.model} | 比例: {args.aspect_ratio} | 尺寸: {args.image_size}")
    print(f"📝 提示词: {args.prompt[:50]}{'...' if len(args.prompt) > 50 else ''}")
    print(f"📁 保存文件: {os.path.abspath(args.output_file)}")
    print("=" * 60)
    
    try:
        # 步骤1: 提交任务
        task_id = submit_generation_task(args.apiBase, args.apiKey, params)
        print(f"✅ 任务提交成功 | ID: {task_id}")
        
        # 步骤2: 轮询结果
        result_data = poll_task_result(
            args.apiBase,
            args.apiKey,
            task_id,
            max_wait=args.max_wait,
            poll_interval=args.poll_interval
        )
        
        # 步骤3: 下载图片
        results = result_data.get("results", [])
        print("results", results)
        if not results:
            raise ValueError("任务成功但未返回任何图片结果")
        
        print(f"\n📥 共 {len(results)} 张图片待下载...")
        success_count = 0
        results = result_data.get("results", [])
        if not results:
            raise ValueError("任务成功但未返回任何图片结果")
        if len(results) > 1:
            print(f"⚠️  注意: 任务返回 {len(results)} 张图片，仅保存第一张到指定文件")

        first_img = results[0]
        img_url = first_img.get("url", "").strip()
        if not img_url:
            raise ValueError("返回的第一张图片URL无效")

        print(f"📥 正在下载图片到: {args.output_file}")
        if not download_image(img_url, args.output_file):
            raise RuntimeError("图片下载失败")
        if first_img.get("content"):
            print(f"ℹ 描述: {first_img['content'][:80]}...")

        print("\n" + "=" * 60)
        print(f"🎉 图片已保存至: {os.path.abspath(args.output_file)}")
        print("=" * 60)
    
    except KeyboardInterrupt:
        print("\n\n⚠️  用户中断操作")
        sys.exit(130)
    except Exception as e:
        print(f"\n❌ 任务失败: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    # 检查requests库
    try:
        import requests
    except ImportError:
        print("错误: 未安装 requests 库。请执行: pip install requests")
        sys.exit(1)
    
    main()