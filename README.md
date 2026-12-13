# 一弧见城 · City Arc Film

给 Codex 一个城市名，让它用一条弧线串起这座城的风物。桥拱接茶盏，茶盏接绣绷，最后一轮月亮落回水乡。

> 用 $city-arc-film 为江苏苏州制作一支 24 秒横屏城市短片。以山塘街的夜桥开场，做原创配乐、36 镜卡点快切、短句字幕和横竖两张封面。

## 第一次使用

1. 打开仓库中的 [city-arc-film](./city-arc-film) 目录，复制浏览器地址栏中的完整链接。
2. 在 Codex 里输入「请用 $skill-installer 安装这个 GitHub 目录下的 Skill」，接着粘贴刚复制的链接。若当前环境没有安装助手，可下载仓库 ZIP，解压后把包含 SKILL.md 的 city-arc-film 文件夹交给 Codex 安装。
3. 安装后在新对话中输入「用 $city-arc-film 做一版泉州，先只给我看分镜，不生图」。检查选材和节奏后，再要求完成整片。

## 它能完成什么

| 环节 | 结果 |
| --- | --- |
| 查证与策划 | 城市意象、取材来源、镜头表和字幕 |
| 画面设计 | 以主体上缘为匹配点，设计无字底图及横竖封面 |
| 配乐与剪辑 | 合成四类音色的配乐或使用已授权音源，按帧设置切点 |
| 成片导出 | 默认 16∶9、1080p、30 fps，短句版、景物题签版、无字无声版及分镜总览 |

文化调研、生成图片和检查视频依赖运行环境提供的工具。图生视频需要额外的模型能力。只有静态素材时，可本地合成水光、蒸汽和扫光。也可直接使用已有视频片段。仓库只含通用工作流、脚本和分镜示例，不含模型、账号、字体、城市素材或成片。

## 试跑一个 6 秒分镜

在下载的仓库中打开 `city-arc-film` 目录。使用 Python 3.10 或更新版，建议在虚拟环境中执行。

```sh
python -m pip install -r requirements.txt
python scripts/film.py plan examples/plan.json
```

这一步无需图片。检查输出目录中的 `分镜.tsv` 和字幕文件。若要试剪，准备两张自己有权使用的横图，一张夜景、一张茶盏，分别放到 `examples/plates/01.png` 和 `examples/plates/02.png`。运行以下命令。

```sh
python scripts/film.py build examples/plan.json
```

打开输出目录中的 `film.mp4` 试听。若字幕显示为方框，将示例里的 `font` 和 `title_font` 设置为电脑上已有的中文字体。渲染需要带 libx264 与 libass 的 FFmpeg，可以用环境变量 `CITY_FFMPEG` 指向兼容的可执行文件。

## 制作参考

- [Skill 工作流](./city-arc-film/SKILL.md)
- [时间轴、配乐与动效参数](./city-arc-film/references/production.md)
- [6 秒示例分镜](./city-arc-film/examples/plan.json)

发布作品前请核对城市意象、素材授权与 AI 内容标注。生成的建筑和器物可能与实景存在差异。
