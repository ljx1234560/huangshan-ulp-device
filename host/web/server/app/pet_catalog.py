from __future__ import annotations

OFFICIAL_FUFU_PET_ID = "fufu"
OFFICIAL_FUFU_NAME = "伏伏"

# These are generation themes, not firmware built-in skin IDs. Keep this list
# server-owned so an API caller cannot replace Fufu's character DNA.
OFFICIAL_FUFU_THEMES: dict[str, str] = {
    "classic": "经典主题：不增加遮挡主体的服饰，使用简洁温暖的浅色背景",
    "christmas": "圣诞主题：小型节日围巾与少量雪花背景，不遮挡耳朵、腮红或尾巴",
    "forest_adventure": "森林探险主题：轻便小背包与柔和林间背景，不改变角色本体",
    "astronaut": "宇航员主题：轻量太空配件与星空背景，头盔不得遮挡耳朵和面部",
}

OFFICIAL_FUFU_DNA = (
    "明黄色主体，标准主色严格为 #FFD44D",
    "两只大而圆的耳朵，耳尖为深棕色，粉色耳朵内侧",
    "两侧完整、清晰的粉红色圆形腮红",
    "完整可见的黄色闪电形尾巴",
    "大头小身、短四肢的 Q 版身体比例",
)


def build_custom_pet_prompt(payload: dict) -> str:
    species = {"fox": "small fox", "cat": "small cat", "rabbit": "small rabbit"}[payload["species"]]
    style = {
        "celestial": "soft celestial 3D cartoon styling with subtle star details",
        "forest": "soft forest-fairytale 3D cartoon styling with natural details",
        "pixel": "polished 3D cartoon styling inspired by clean pixel geometry, not pixelated output",
    }[payload["style"]]
    personality = {
        "energetic": "energetic and friendly",
        "gentle": "gentle and calm",
        "curious": "curious and adventurous",
    }[payload["personality"]]
    description = payload.get("description", "")
    custom = f" Additional original details: {description}." if description else ""
    return (
        f"Create an original VelaPet virtual companion named {payload['name']}: a {personality} {species} "
        f"with {payload['color']} as the primary color, {style}.{custom} "
        "Unified VelaPet visual system: cute, refined, soft 3D cartoon, full body visible, centered subject, "
        "clear silhouette, balanced proportions, expressive but simple face, single character, no text, no logo, "
        "no watermark, no branded character, no copyrighted franchise, clean background, suitable for later "
        "conversion to a small wearable display asset."
    )


def build_official_fufu_prompt(payload: dict) -> str:
    theme = payload.get("theme")
    if theme not in OFFICIAL_FUFU_THEMES:
        raise ValueError("不支持的官方伏伏主题")
    dna = "；".join(OFFICIAL_FUFU_DNA)
    return (
        "创作 VelaPet 官方唯一角色『伏伏』，pet_id=fufu，角色设定为元气电气鼠。"
        f"必须逐项保持角色 DNA：{dna}。"
        "辅助面部特征固定为带高光的黑色大眼睛、小巧黑色鼻子、微笑嘴巴和浅黄色腹部。"
        "整体必须是柔和、简洁、圆润、亲和的 2D 手绘卡通风格，单一角色、全身完整居中入镜，"
        "两只耳朵和完整闪电形尾巴都清楚可见。"
        f"本次仅应用主题变化：{OFFICIAL_FUFU_THEMES[theme]}。"
        "主题只能改变服饰、配件、场景和背景；禁止改变主体颜色、物种、耳尖、腮红、尾巴、身体比例、"
        "眼睛、鼻子、嘴巴结构；服饰和道具不得遮挡核心特征。"
        "背景简洁，禁止文字、Logo、水印、知名版权角色或其他角色，便于后续固件素材转换。"
    )


def build_pet_prompt(payload: dict) -> str:
    mode = payload.get("mode", "custom_pet")
    if mode == "official_fufu":
        return build_official_fufu_prompt(payload)
    if mode == "custom_pet":
        return build_custom_pet_prompt(payload)
    raise ValueError("不支持的萌宠生成模式")
