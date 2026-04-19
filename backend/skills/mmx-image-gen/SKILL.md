---
name: "MiniMax Image Generation"
description: "调用 MiniMax API 进行文生图或图生图，支持 image-01/image-01-live 双模型、多种比例、画风控制与本地参考图"
version: "0.0.1"
tags: ["image-generation", "ai-art", "text-to-image", "image-editing", "vision"]
author: "特里"
priority: 90
when_to_use: "When the user wants to generate images from text descriptions or edit existing images using AI"
argument_hint: "--prompt '...' --output_file '...'"
allowed_tools: [read, bash]
user_invocable: false
context: inline
config:
  properties:
    apiKey:
      type: string
      description: API 密钥（Bearer Token）
    apiBase:
      type: string
      description: API 服务基础地址
      default: "https://api.minimaxi.com"
    model:
      type: string
      description: 使用的模型
      default: "image-01"
    aspect_ratio:
      type: string
      description: 图像宽高比
      default: "1:1"
    response_format:
      type: string
      description: 返回格式
      default: "url"
    n:
      type: integer
      description: 单次生成图片数量
      default: 1
---

# MiniMax AI 绘图

使用 MiniMax image-01 / image-01-live 模型进行文本生成图片（文生图）或参考图编辑（图生图），支持多种比例、画风控制与本地参考图。

## 📌 功能描述

本技能封装了 MiniMax 图像生成 API，提供以下核心能力：

- **文生图**：通过自然语言描述生成高质量图片
- **图生图**：上传本地参考图，基于人物主体进行风格迁移或重绘
- **双模型支持**：`image-01`（通用）、`image-01-live`（支持画风 + 图生图）
- **灵活配置**：自定义图片比例、生成数量、prompt 自动优化
- **本地化处理**：图片直接下载保存到指定路径

## 🔧 技术实现

- apiBase 默认取自 `config.apiBase`（配置于 config.yaml）
- 调用 MiniMax REST API (`POST {config.apiBase}/v1/image_generation`)
- 参考图自动转 Base64 Data URL 上传
- 同步接口，直接返回结果，无需轮询

## 📦 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `prompt` | string | ✅ | - | 生图提示词，最多 1500 字符 |
| `output_file` | string | ✅ | - | 保存路径（含文件名），支持文件或目录 |
| `model` | string | ❌ | `image-01` | 模型：`image-01` / `image-01-live` |
| `aspect_ratio` | string | ❌ | `1:1` | 比例：`1:1` `16:9` `4:3` `3:2` `2:3` `3:4` `9:16` `21:9` |
| `response_format` | string | ❌ | `url` | 返回格式：`url` / `base64` |
| `n` | int | ❌ | `1` | 生成数量，1-9 |
| `reference_image` | string | ❌ | - | 参考图路径（本地文件或 URL） |
| `style_type` | string | ❌ | - | 画风类型：`漫画` `元气` `中世纪` `水彩`（仅 image-01-live） |
| `style_weight` | float | ❌ | `0.8` | 画风权重，范围 (0, 1] |
| `prompt_optimizer` | bool | ❌ | `false` | 是否开启 prompt 自动优化 |
| `aigc_watermark` | bool | ❌ | `false` | 是否添加水印 |
| `seed` | int | ❌ | - | 随机种子，用于复现结果 |

## 🚀 使用示例

### 基础文生图

```bash
python main.py --apiKey {config.apiKey} --prompt "威尼斯海滩，一个穿白色T恤的男人" --output_file ./beach.png --aspect_ratio 16:9 --n 3
```

### 图生图（参考本地图片）

```bash
python main.py --apiKey {config.apiKey} --prompt "将照片转为赛博朋克风格" --output_file ./cyberpunk.png --reference_image ./photo.jpg
```

### 使用画风（仅 image-01-live）

```bash
python main.py --apiKey {config.apiKey} --prompt "一位骑士在中世纪城堡前" --output_file ./knight.png --model image-01-live --style_type "中世纪"
```

## ⚠️ 注意事项

- `image-01-live` 支持画风和图生图；`image-01` 不支持画风
- URL 有效期 24 小时，请及时保存
- 参考图支持公网 URL 或本地文件（自动转 base64）
- 本地图片要求：JPG/PNG，小于 10MB，建议单人正面照
