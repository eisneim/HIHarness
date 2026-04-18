---
name: "Grs Nano Banana AI Image Generation"
description: "调用国内代理API的nano-banana系列模型进行文生图或图生图，支持多模型、多比例、本地参考图与高清输出"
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
      default: "https://grsai.dakka.com.cn"
---

# Grs Nano Banana AI绘图(适用于国内网络环境)
（适用于国内网络环境）使用 nano-banana 系列 AI 模型进行文本生成图片（文生图）或参考图编辑（图生图），支持多种模型、比例和分辨率配置。

## 📌 功能描述

本技能封装了 grs-nano-banana 生图 API，提供以下核心能力：

- **文生图**：通过自然语言描述生成高质量图片
- **图生图**：上传本地参考图，基于参考图进行风格迁移、内容编辑或重绘
- **多模型选择**：支持 fast / 标准 / pro / vip / 4k-vip 等不同性能等级的模型
- **灵活配置**：自定义图片比例、分辨率、生成质量
- **本地化处理**：图片直接下载保存到指定路径，无需 webhook 服务

## 🔧 技术实现
- apiBase默认取自 `config.apiBase`（配置于 config.yaml）
- 调用 grs-nano-banana REST API (`{config.apiBase}/v1/draw/nano-banana`)
- 本地轮询任务状态 (`{config.apiBase}/v1/draw/result`)
- 参考图自动转 Base64 上传

## 📦 参数说明

| 参数 | 类型 | 必填 | 默认值 | 说明 |
|------|------|------|--------|------|
| `prompt` | string | ✅ | - | 生图提示词（中文/英文），描述你想要的画面内容 |
| `output_file` | string | ✅ | - | 生成图片的保存路径（含文件名），如 `./result.png` |
| `model` | string | ❌ | `nano-banana-fast` | 使用的模型，可选：<br>`nano-banana-fast`（快速）<br>`nano-banana`（标准）<br>`nano-banana-pro`（专业）<br>`nano-banana-pro-vip`（VIP）<br>`nano-banana-pro-4k-vip`（4K VIP） |
| `aspect_ratio` | string | ❌ | `auto` | 输出图片比例，可选：<br>`auto` `1:1` `16:9` `9:16` `4:3` `3:4` `3:2` `2:3` `5:4` `4:5` `21:9` |
| `image_size` | string | ❌ | `2K` | 输出图片尺寸，可选：<br>`1K` `2K` `4K`<br>⚠️ 注意：部分模型有尺寸限制（如 4k-vip 仅支持 4K） |
| `ref_images` | string[] | ❌ | - | 参考图本地路径列表（图生图模式），支持 jpg/png/gif/webp/bmp<br>示例：`a.jpg` `style_ref.png`<br>上传后自动转为 Base64 |
| `max_wait` | int | ❌ | `600` | 任务最大等待时间（秒），超时则放弃 |
| `poll_interval` | int | ❌ | `2` | 轮询任务状态的间隔时间（秒） |

## 🚀 使用示例

### 通过脚本调用
```bash
python main.py --apiKey {config.apiKey} --apiBase {config.apiBase} --prompt "把参考图变成：studio ghibli style风格，全家福，春节气氛, 背景春节装饰；请尽量保持参考图人物脸部特征;" --output-file ./ref_ghibli_family-pro-2.png --ref-images ./ref2.jpg --model nano-banana
```

### 示例 1：基础文生图（快速模型）
生成一张樱花树下的柴犬图片，保存到当前目录：

```yaml
skills:
  - grs-nano-banana:
      prompt: "一只可爱的柴犬坐在樱花树下，阳光透过花瓣洒落，日系插画风格"
      output_file: "./sakura_dog.png"
      model: "nano-banana-fast"
      aspect_ratio: "9:16"
```
预期结果：生成竖版手机壁纸尺寸的图片，保存为 sakura_dog.png

### 示例 2：图生图 - 风格迁移
基于本地参考图进行风格迁移：
```yaml
kills:
  - grs-nano-banana:
      prompt: "将这张照片转换为赛博朋克风格，霓虹灯光，未来都市"
      output_file: "./cyberpunk_result.png"
      model: "nano-banana-pro"
      ref_images:
        - "./photo.jpg"
      aspect_ratio: "1:1"
```
预期结果：读取 photo.jpg 作为参考，生成赛博朋克风格的重绘版本

### 示例 4：图生图 - 多参考图控制
使用多张参考图进行内容融合：
```yaml
skills:
  - grs-nano-banana:
      prompt: "融合这两张图片的风格和构图，生成一张新的艺术作品"
      output_file: "./fusion_art.png"
      model: "nano-banana-pro-vip"
      ref_images:
        - "~/style_ref.jpg"
        - "~/composition_ref.png"
      image_size: "2K"
```
预期结果：结合两张参考图的风格和构图特征，生成融合结果

### ⚠️ 注意事项
- fast 模型：约 10-30 秒
- pro 模型：约 30-60 秒
- 4K VIP 模型：约 60-120 秒
- 可通过 max_wait 调整超时阈值, 默认是240秒

