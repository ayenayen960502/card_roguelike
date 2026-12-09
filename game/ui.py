import math
import pygame
from .settings import *

_FONT_CACHE = {}


def get_font(size, bold=False):
    key = (int(size), bool(bold))
    font = _FONT_CACHE.get(key)
    if font is None:
        font = pygame.font.SysFont("microsoftjhenghei,pingfangtc,notosanstc,arial", int(size), bold=bold)
        _FONT_CACHE[key] = font
    return font


def draw_text(screen, text, x, y, size=20, color=TEXT, center=False, right=False, bold=False):
    font = get_font(size, bold)
    surface = font.render(str(text), True, color)
    rect = surface.get_rect()
    if center:
        rect.center = (x, y)
    elif right:
        rect.topright = (x, y)
    else:
        rect.topleft = (x, y)
    screen.blit(surface, rect)
    return rect


def draw_wrapped_text(screen, text, rect, size=15, color=TEXT, line_spacing=4, center=True, max_lines=5, bold=False):
    font = get_font(size, bold)
    paragraphs = str(text).split("\n")
    lines = []
    for para in paragraphs:
        line = ""
        for ch in para:
            if font.size(line + ch)[0] <= rect.width:
                line += ch
            else:
                if line:
                    lines.append(line)
                line = ch
        if line:
            lines.append(line)
    lines = lines[:max_lines]
    total_h = len(lines) * (size + line_spacing) - line_spacing if lines else 0
    start_y = rect.y + max(0, (rect.height - total_h) // 2) if center else rect.y
    for i, line in enumerate(lines):
        surf = font.render(line, True, color)
        if center:
            r = surf.get_rect(centerx=rect.centerx, y=start_y + i * (size + line_spacing))
        else:
            r = surf.get_rect(x=rect.x, y=start_y + i * (size + line_spacing))
        screen.blit(surf, r)


def draw_panel(screen, rect, fill=PANEL, border=PANEL_BORDER, border_width=2, radius=12, shadow=True):
    r = pygame.Rect(rect)
    if shadow:
        sh = r.move(0, 4)
        pygame.draw.rect(screen, (9, 11, 18), sh, border_radius=radius)
    pygame.draw.rect(screen, fill, r, border_radius=radius)
    if border_width > 0:
        pygame.draw.rect(screen, border, r, border_width, border_radius=radius)


def draw_button(screen, label, rect, color=GREEN, text_color=DARK_TEXT, hovered=False, disabled=False, size=18, radius=10):
    r = pygame.Rect(rect)
    if disabled:
        fill = (62, 68, 82)
        border = (85, 92, 108)
        tc = MUTED
    else:
        fill = tuple(min(255, c + 22) for c in color) if hovered else color
        border = tuple(min(255, c + 48) for c in color) if hovered else tuple(max(0, c - 35) for c in color)
        tc = text_color
    pygame.draw.rect(screen, (10, 12, 18), r.move(0, 3), border_radius=radius)
    pygame.draw.rect(screen, fill, r, border_radius=radius)
    pygame.draw.rect(screen, border, r, 2, border_radius=radius)
    draw_text(screen, label, r.centerx, r.centery, size, tc, center=True, bold=True)


def draw_hp_bar(screen, x, y, width, height, current, maximum, block=0):
    bar_rect = pygame.Rect(x, y, width, height)
    pygame.draw.rect(screen, (30, 34, 46), bar_rect, border_radius=height // 2)
    ratio = max(0.0, min(1.0, current / max(1, maximum)))
    fill_w = int(width * ratio)
    if fill_w > 0:
        fill_color = RED if block <= 0 else (188, 92, 118)
        pygame.draw.rect(screen, fill_color, (x, y, fill_w, height), border_radius=height // 2)
    border_col = BLUE if block > 0 else (16, 19, 28)
    pygame.draw.rect(screen, border_col, bar_rect, 2, border_radius=height // 2)
    draw_text(screen, f"{current} / {maximum}", bar_rect.centerx, bar_rect.centery, max(12, height - 4), TEXT, center=True, bold=True)
    if block > 0:
        # 盾牌標章
        sx, sy = x - 14, y + height // 2
        pts = [(sx, sy - 12), (sx + 11, sy - 7), (sx + 9, sy + 5), (sx, sy + 12), (sx - 9, sy + 5), (sx - 11, sy - 7)]
        pygame.draw.polygon(screen, BLUE, pts)
        pygame.draw.polygon(screen, (210, 236, 255), pts, 2)
        draw_text(screen, str(block), sx, sy, 13, DARK_TEXT, center=True, bold=True)


def draw_tooltip(screen, title, body, anchor_pos, title_color=GOLD):
    mx, my = anchor_pos
    w = 270
    font_b = get_font(14)
    # 估算行數
    lines = []
    for para in body.split("\n"):
        line = ""
        for ch in para:
            if font_b.size(line + ch)[0] <= w - 24:
                line += ch
            else:
                lines.append(line)
                line = ch
        if line:
            lines.append(line)
    h = 44 + len(lines) * 19 + 10
    x = mx + 16
    y = my + 16
    if x + w > WIDTH - 10:
        x = mx - w - 12
    if y + h > HEIGHT - 10:
        y = my - h - 12
    x = max(10, x)
    y = max(10, y)
    rect = pygame.Rect(x, y, w, h)
    draw_panel(screen, rect, fill=(22, 26, 38), border=GOLD_DARK, border_width=2, radius=9, shadow=True)
    draw_text(screen, title, x + 12, y + 10, 16, title_color, bold=True)
    for i, line in enumerate(lines):
        draw_text(screen, line, x + 12, y + 36 + i * 19, 14, TEXT)


def draw_card_art(screen, card, rect):
    """根據卡牌 art_icon 繪製精緻向量圖示。"""
    cx, cy = rect.centerx, rect.centery
    pygame.draw.rect(screen, (24, 28, 40), rect, border_radius=8)
    # 內部柔光圓
    glow_col = tuple(min(255, c + 25) for c in card.color)
    pygame.draw.circle(screen, glow_col, (cx, cy), min(rect.width, rect.height) // 2 - 4)
    pygame.draw.circle(screen, (28, 33, 46), (cx, cy), min(rect.width, rect.height) // 2 - 9)

    icon = getattr(card, "icon", "sword")
    if icon == "sword":
        pygame.draw.line(screen, (235, 240, 248), (cx - 16, cy + 16), (cx + 16, cy - 16), 5)
        pygame.draw.line(screen, GOLD, (cx - 12, cy + 4), (cx - 2, cy + 14), 4)
        pygame.draw.circle(screen, GOLD, (cx - 17, cy + 17), 4)
    elif icon == "heavy":
        pygame.draw.polygon(screen, (235, 195, 110), [(cx - 6, cy - 18), (cx + 18, cy - 14), (cx + 12, cy + 4), (cx - 12, cy - 4)])
        pygame.draw.line(screen, (185, 130, 82), (cx - 16, cy + 18), (cx + 4, cy - 4), 5)
    elif icon == "cleave":
        pygame.draw.arc(screen, ORANGE, (cx - 22, cy - 16, 44, 34), 0.2, 2.8, 5)
        pygame.draw.arc(screen, GOLD, (cx - 18, cy - 10, 36, 26), 0.3, 2.7, 3)
    elif icon == "twin":
        pygame.draw.line(screen, (230, 238, 248), (cx - 16, cy + 14), (cx + 10, cy - 14), 4)
        pygame.draw.line(screen, (230, 238, 248), (cx - 8, cy + 16), (cx + 18, cy - 12), 4)
    elif icon == "shield":
        pts = [(cx, cy - 18), (cx + 16, cy - 10), (cx + 13, cy + 7), (cx, cy + 18), (cx - 13, cy + 7), (cx - 16, cy - 10)]
        pygame.draw.polygon(screen, BLUE, pts)
        pygame.draw.polygon(screen, (215, 238, 255), pts, 2)
    elif icon == "shield_bash":
        pts = [(cx - 4, cy - 16), (cx + 12, cy - 8), (cx + 9, cy + 8), (cx - 4, cy + 16), (cx - 16, cy + 6), (cx - 16, cy - 8)]
        pygame.draw.polygon(screen, BLUE, pts)
        pygame.draw.line(screen, ORANGE, (cx + 10, cy - 10), (cx + 22, cy - 14), 3)
        pygame.draw.line(screen, ORANGE, (cx + 12, cy), (cx + 24, cy), 3)
        pygame.draw.line(screen, ORANGE, (cx + 10, cy + 10), (cx + 22, cy + 14), 3)
    elif icon == "poison":
        pygame.draw.circle(screen, POISON_COLOR, (cx, cy + 5), 13)
        pygame.draw.rect(screen, (200, 235, 210), (cx - 5, cy - 16, 10, 10), border_radius=2)
        pygame.draw.circle(screen, (210, 255, 215), (cx - 4, cy + 2), 3)
        pygame.draw.circle(screen, (210, 255, 215), (cx + 5, cy + 8), 2)
    elif icon == "poison_cloud":
        pygame.draw.circle(screen, (82, 182, 95), (cx - 10, cy + 2), 11)
        pygame.draw.circle(screen, POISON_COLOR, (cx + 8, cy + 4), 12)
        pygame.draw.circle(screen, (140, 230, 145), (cx, cy - 6), 11)
    elif icon == "draw":
        pygame.draw.rect(screen, (220, 230, 240), (cx - 16, cy - 12, 18, 24), border_radius=3)
        pygame.draw.rect(screen, CYAN, (cx - 2, cy - 14, 18, 24), border_radius=3)
        pygame.draw.rect(screen, TEXT, (cx - 2, cy - 14, 18, 24), 2, border_radius=3)
    elif icon == "energy":
        pts = [(cx + 2, cy - 18), (cx - 10, cy + 2), (cx, cy + 2), (cx - 4, cy + 18), (cx + 12, cy - 2), (cx + 2, cy - 2)]
        pygame.draw.polygon(screen, GOLD, pts)
    elif icon == "power":
        pts = [(cx, cy - 18), (cx + 6, cy - 4), (cx + 18, cy - 4), (cx + 8, cy + 5), (cx + 12, cy + 18),
               (cx, cy + 10), (cx - 12, cy + 18), (cx - 8, cy + 5), (cx - 18, cy - 4), (cx - 6, cy - 4)]
        pygame.draw.polygon(screen, PURPLE, pts)
        pygame.draw.polygon(screen, GOLD, pts, 2)
    elif icon == "debuff":
        pygame.draw.circle(screen, (185, 95, 165), (cx, cy), 14, 3)
        pygame.draw.line(screen, RED, (cx - 10, cy - 10), (cx + 10, cy + 10), 4)
        pygame.draw.line(screen, RED, (cx + 10, cy - 10), (cx - 10, cy + 10), 4)
    elif icon == "thorns":
        for ang in range(0, 360, 45):
            rad = math.radians(ang)
            x1, y1 = cx + math.cos(rad) * 7, cy + math.sin(rad) * 7
            x2, y2 = cx + math.cos(rad) * 18, cy + math.sin(rad) * 18
            pygame.draw.line(screen, ORANGE, (x1, y1), (x2, y2), 3)
        pygame.draw.circle(screen, (95, 130, 85), (cx, cy), 8)
    elif icon == "blood":
        pts = [(cx, cy - 18), (cx + 13, cy + 3), (cx + 8, cy + 14), (cx, cy + 17), (cx - 8, cy + 14), (cx - 13, cy + 3)]
        pygame.draw.polygon(screen, RED, pts)
        pygame.draw.circle(screen, (255, 170, 170), (cx - 4, cy + 4), 3)
    else:
        pygame.draw.circle(screen, GOLD, (cx, cy), 13, 3)

    pygame.draw.rect(screen, (80, 92, 118), rect, 1, border_radius=8)


def draw_card_widget(screen, card, rect, playable=True, hovered=False, selected=False, dynamic_desc=None, price=None):
    r = pygame.Rect(rect)
    if hovered:
        r = r.move(0, -18)

    rarity_col = RARITY_COLORS.get(card.rarity, GOLD)
    base_col = CARD_TYPE_COLORS.get(card.card_type, card.color)
    if not playable:
        base_col = tuple(max(24, int(c * 0.55)) for c in base_col)

    # 陰影與外框光暈
    pygame.draw.rect(screen, (8, 10, 16), r.move(0, 6), border_radius=13)
    if hovered or selected:
        glow = r.inflate(8, 8)
        pygame.draw.rect(screen, GOLD if selected else rarity_col, glow, 3, border_radius=15)

    pygame.draw.rect(screen, base_col, r, border_radius=13)
    border_col = GOLD if selected else (rarity_col if playable else (80, 85, 96))
    pygame.draw.rect(screen, border_col, r, 3, border_radius=13)

    # 標題條
    header_rect = pygame.Rect(r.x + 8, r.y + 8, r.width - 16, 28)
    pygame.draw.rect(screen, (22, 26, 38), header_rect, border_radius=7)
    name_col = GREEN if card.upgraded else TEXT
    name_size = 16 if len(card.name) <= 5 else 14
    draw_text(screen, card.name, r.centerx + 8, header_rect.centery, name_size, name_col, center=True, bold=True)

    # 能量水晶球（左上角）
    orb_x, orb_y = r.x + 14, r.y + 16
    orb_col = BLUE if playable else (76, 82, 95)
    pygame.draw.circle(screen, (15, 20, 30), (orb_x, orb_y), 16)
    pygame.draw.circle(screen, orb_col, (orb_x, orb_y), 14)
    pygame.draw.circle(screen, (225, 240, 255), (orb_x, orb_y), 14, 2)
    draw_text(screen, str(card.cost), orb_x, orb_y, 16, TEXT, center=True, bold=True)

    # 插畫區
    art_h = max(46, int(r.height * 0.30))
    art_rect = pygame.Rect(r.x + 12, r.y + 42, r.width - 24, art_h)
    draw_card_art(screen, card, art_rect)

    # 類型 + 稀有度小標籤
    tag_y = art_rect.bottom + 12
    tag_text = f"{card.card_type} · {card.rarity}"
    draw_text(screen, tag_text, r.centerx, tag_y, 12, rarity_col, center=True, bold=True)

    # 描述框
    desc_y = tag_y + 11
    desc_h = r.bottom - desc_y - (26 if price is not None else 10)
    desc_rect = pygame.Rect(r.x + 10, desc_y, r.width - 20, max(36, desc_h))
    pygame.draw.rect(screen, (20, 24, 34), desc_rect, border_radius=7)
    desc = dynamic_desc if dynamic_desc is not None else card.get_description()
    desc_size = 13 if r.width < 155 else 14
    draw_wrapped_text(screen, desc, desc_rect.inflate(-8, -6), size=desc_size, color=TEXT, line_spacing=3, center=True, max_lines=4)

    if price is not None:
        draw_text(screen, f"{price} 金幣", r.centerx, r.bottom - 14, 15, GOLD, center=True, bold=True)
    return r


def draw_hero_sprite(screen, cx, cy, t, anim_offset_x=0, hurt_flash=0.0):
    bob = int(math.sin(t * 2.8) * 4)
    x = int(cx + anim_offset_x)
    y = int(cy + bob)

    # 腳下陰影
    pygame.draw.ellipse(screen, (10, 12, 20), (cx - 46, cy + 56, 92, 20))

    # 披風
    cape_col = (145, 48, 58) if hurt_flash <= 0 else (245, 220, 220)
    pygame.draw.polygon(screen, cape_col, [(x - 24, y - 16), (x - 46, y + 48), (x + 12, y + 48), (x + 14, y - 12)])

    # 身體盔甲
    armor_col = (88, 108, 142) if hurt_flash <= 0 else (255, 245, 245)
    pygame.draw.rect(screen, armor_col, (x - 22, y - 12, 44, 52), border_radius=12)
    pygame.draw.rect(screen, (165, 185, 215), (x - 22, y - 12, 44, 52), 2, border_radius=12)
    # 胸口金紋
    pygame.draw.polygon(screen, GOLD, [(x, y - 2), (x + 9, y + 10), (x, y + 22), (x - 9, y + 10)])

    # 頭部頭盔
    pygame.draw.circle(screen, (112, 130, 165) if hurt_flash <= 0 else (255, 255, 255), (x, y - 34), 22)
    pygame.draw.rect(screen, (26, 30, 44), (x - 12, y - 38, 24, 9), border_radius=4)
    pygame.draw.circle(screen, CYAN, (x - 5, y - 34), 3)
    pygame.draw.circle(screen, CYAN, (x + 5, y - 34), 3)
    # 頭盔羽飾
    pygame.draw.polygon(screen, RED, [(x - 4, y - 55), (x - 22, y - 66), (x - 10, y - 48)])

    # 長劍（右手）
    pygame.draw.line(screen, (226, 236, 248), (x + 28, y + 18), (x + 56, y - 32), 6)
    pygame.draw.line(screen, GOLD, (x + 22, y + 6), (x + 38, y + 18), 5)

    # 盾牌（左手前）
    pts = [(x - 28, y - 6), (x - 10, y + 2), (x - 13, y + 28), (x - 28, y + 38), (x - 42, y + 28), (x - 45, y + 2)]
    pygame.draw.polygon(screen, BLUE_DARK, pts)
    pygame.draw.polygon(screen, GOLD, pts, 3)


def draw_enemy_sprite(screen, enemy, cx, cy, t, selected=False, hurt_flash=0.0, lunge_x=0):
    bob = int(math.sin(t * 3.1 + cx * 0.02) * 5)
    x = int(cx + lunge_x)
    y = int(cy + bob)
    scale = 1.25 if enemy.is_boss else (1.12 if enemy.is_elite else 1.0)
    r = int(46 * scale)

    # 腳下陰影與選中光環
    shadow_w = int(96 * scale)
    pygame.draw.ellipse(screen, (10, 12, 20), (cx - shadow_w // 2, cy + int(50 * scale), shadow_w, 20))
    if selected:
        pulse = int(math.sin(t * 6) * 3)
        pygame.draw.ellipse(screen, GOLD, (cx - shadow_w // 2 - 8 - pulse, cy + int(46 * scale) - 3, shadow_w + 16 + pulse * 2, 28), 3)

    base = (255, 240, 240) if hurt_flash > 0 else enemy.color
    hi = tuple(min(255, c + 42) for c in base)
    dark = tuple(max(0, c - 38) for c in base)
    kind = getattr(enemy, "sprite_kind", "slime")

    if kind == "slime":
        pygame.draw.ellipse(screen, base, (x - r, y - int(r * 0.55), r * 2, int(r * 1.45)))
        pygame.draw.ellipse(screen, hi, (x - int(r * 0.65), y - int(r * 0.4), int(r * 1.1), int(r * 0.65)))
        pygame.draw.circle(screen, (20, 22, 30), (x - 14, y + 4), 6)
        pygame.draw.circle(screen, (20, 22, 30), (x + 14, y + 4), 6)
        pygame.draw.circle(screen, TEXT, (x - 12, y + 2), 2)
        pygame.draw.circle(screen, TEXT, (x + 16, y + 2), 2)
    elif kind == "goblin":
        # 尖耳朵
        pygame.draw.polygon(screen, base, [(x - 24, y - 16), (x - 48, y - 28), (x - 20, y - 2)])
        pygame.draw.polygon(screen, base, [(x + 24, y - 16), (x + 48, y - 28), (x + 20, y - 2)])
        pygame.draw.rect(screen, dark, (x - 24, y + 4, 48, 42), border_radius=10)
        pygame.draw.circle(screen, base, (x, y - 12), 26)
        pygame.draw.circle(screen, ORANGE, (x - 9, y - 14), 5)
        pygame.draw.circle(screen, ORANGE, (x + 9, y - 14), 5)
        # 匕首
        pygame.draw.line(screen, (220, 228, 238), (x - 26, y + 18), (x - 48, y - 8), 5)
    elif kind == "mage":
        # 法袍與帽
        pygame.draw.polygon(screen, dark, [(x, y - 20), (x - 34, y + 48), (x + 34, y + 48)])
        pygame.draw.circle(screen, (232, 232, 226) if hurt_flash <= 0 else (255, 255, 255), (x, y - 22), 20)
        pygame.draw.polygon(screen, base, [(x, y - 66), (x - 28, y - 34), (x + 28, y - 34)])
        pygame.draw.circle(screen, PURPLE, (x - 7, y - 22), 4)
        pygame.draw.circle(screen, PURPLE, (x + 7, y - 22), 4)
        # 法杖
        pygame.draw.line(screen, (150, 118, 84), (x + 32, y - 28), (x + 32, y + 46), 5)
        pygame.draw.circle(screen, PURPLE, (x + 32, y - 34), 10)
        pygame.draw.circle(screen, CYAN, (x + 32, y - 34), 5)
    elif kind == "bat":
        wing_y = int(math.sin(t * 10) * 14)
        pygame.draw.polygon(screen, dark, [(x - 10, y), (x - 58, y - 24 + wing_y), (x - 40, y + 18)])
        pygame.draw.polygon(screen, dark, [(x + 10, y), (x + 58, y - 24 + wing_y), (x + 40, y + 18)])
        pygame.draw.circle(screen, base, (x, y), 24)
        pygame.draw.polygon(screen, base, [(x - 14, y - 18), (x - 20, y - 38), (x - 4, y - 22)])
        pygame.draw.polygon(screen, base, [(x + 14, y - 18), (x + 20, y - 38), (x + 4, y - 22)])
        pygame.draw.circle(screen, RED, (x - 8, y - 4), 4)
        pygame.draw.circle(screen, RED, (x + 8, y - 4), 4)
    elif kind == "golem":
        pygame.draw.polygon(screen, dark, [(x - 42, y - 26), (x + 42, y - 26), (x + 34, y + 48), (x - 34, y + 48)])
        pygame.draw.polygon(screen, base, [(x - 36, y - 32), (x + 36, y - 32), (x + 44, y + 14), (x - 44, y + 14)])
        # 尖刺
        for sx in (-34, 0, 34):
            pygame.draw.polygon(screen, ORANGE, [(x + sx - 8, y - 32), (x + sx, y - 52), (x + sx + 8, y - 32)])
        pygame.draw.rect(screen, GOLD, (x - 18, y - 12, 36, 8), border_radius=3)
    elif kind == "knight":
        pygame.draw.rect(screen, dark, (x - 30, y - 14, 60, 62), border_radius=12)
        pygame.draw.circle(screen, base, (x, y - 30), 25)
        pygame.draw.polygon(screen, GOLD, [(x - 20, y - 46), (x - 34, y - 66), (x - 10, y - 52)])
        pygame.draw.polygon(screen, GOLD, [(x + 20, y - 46), (x + 34, y - 66), (x + 10, y - 52)])
        pygame.draw.rect(screen, RED, (x - 14, y - 33, 28, 6), border_radius=2)
        pygame.draw.line(screen, (215, 222, 236), (x - 42, y - 38), (x - 42, y + 46), 7)
    elif kind == "boss_gatekeeper":
        # 深淵守門者：巨大鎧甲與光環
        pygame.draw.circle(screen, (80, 34, 48), (x, y - 6), 66, 4)
        pygame.draw.polygon(screen, dark, [(x - 54, y - 28), (x + 54, y - 28), (x + 42, y + 58), (x - 42, y + 58)])
        pygame.draw.circle(screen, base, (x, y - 36), 34)
        # 雙角
        pygame.draw.polygon(screen, GOLD, [(x - 24, y - 56), (x - 52, y - 86), (x - 8, y - 64)])
        pygame.draw.polygon(screen, GOLD, [(x + 24, y - 56), (x + 52, y - 86), (x + 8, y - 64)])
        pygame.draw.circle(screen, GOLD, (x - 12, y - 38), 6)
        pygame.draw.circle(screen, GOLD, (x + 12, y - 38), 6)
        # 巨斧
        pygame.draw.line(screen, (145, 115, 95), (x - 58, y - 56), (x - 58, y + 58), 7)
        pygame.draw.polygon(screen, (220, 88, 92), [(x - 58, y - 48), (x - 90, y - 26), (x - 58, y - 4)])
    elif kind == "boss_dragon":
        # 虛空龍皇：巨翼與龍首
        wing_flap = int(math.sin(t * 4.2) * 12)
        pygame.draw.polygon(screen, (72, 34, 96), [(x - 18, y - 10), (x - 98, y - 68 + wing_flap), (x - 76, y + 36)])
        pygame.draw.polygon(screen, (72, 34, 96), [(x + 18, y - 10), (x + 98, y - 68 + wing_flap), (x + 76, y + 36)])
        pygame.draw.ellipse(screen, dark, (x - 46, y - 24, 92, 82))
        pygame.draw.circle(screen, base, (x, y - 38), 32)
        pygame.draw.polygon(screen, PURPLE, [(x - 18, y - 62), (x - 38, y - 94), (x - 4, y - 68)])
        pygame.draw.polygon(screen, PURPLE, [(x + 18, y - 62), (x + 38, y - 94), (x + 4, y - 68)])
        pygame.draw.circle(screen, CYAN, (x - 12, y - 40), 6)
        pygame.draw.circle(screen, CYAN, (x + 12, y - 40), 6)
        pygame.draw.circle(screen, GOLD, (x, y + 8), 14)
    else:
        pygame.draw.circle(screen, base, (x, y), r)
        pygame.draw.circle(screen, hi, (x, y - 12), int(r * 0.6))
        pygame.draw.circle(screen, (20, 24, 34), (x - 12, y - 8), 6)
        pygame.draw.circle(screen, (20, 24, 34), (x + 12, y - 8), 6)


def draw_intent_badge(screen, enemy, player, cx, cy):
    """在敵人頭上繪製清楚的行動意圖徽章（自動計算力量、虛弱、玩家易傷後的實際傷害）。"""
    action = enemy.intent.get("type", "attack")
    val = enemy.intent.get("value", 0)
    hits = enemy.intent.get("hits", 1)
    label = ""
    col = GOLD
    if action in ("attack", "attack_debuff", "attack_drain"):
        dmg = enemy.calc_attack_damage(val, player)
        label = f"攻擊 {dmg}" + (f"×{hits}" if hits > 1 else "")
        if action == "attack_debuff":
            label += " + 減益"
        elif action == "attack_drain":
            label += " 吸血"
        col = RED
    elif action == "defend":
        label = f"格擋 {val}"
        col = BLUE
    elif action == "buff":
        label = f"強化 +{val}"
        col = PURPLE
    elif action == "debuff":
        label = "施放減益"
        col = POISON_COLOR
    elif action == "defend_buff":
        label = f"格擋 {val} + 強化"
        col = CYAN
    else:
        label = enemy.intent.get("label", "行動")

    w = max(96, len(label) * 12 + 24)
    rect = pygame.Rect(cx - w // 2, cy - 16, w, 30)
    pygame.draw.rect(screen, (20, 24, 36), rect, border_radius=15)
    pygame.draw.rect(screen, col, rect, 2, border_radius=15)
    draw_text(screen, label, rect.centerx, rect.centery, 14, col, center=True, bold=True)
    return rect


def draw_relic_icon(screen, relic_name, rect, color=GOLD, hovered=False):
    r = pygame.Rect(rect)
    pygame.draw.rect(screen, PANEL_LIGHT if hovered else PANEL, r, border_radius=8)
    pygame.draw.rect(screen, GOLD if hovered else color, r, 2, border_radius=8)
    cx, cy = r.centerx, r.centery
    pygame.draw.circle(screen, color, (cx, cy), min(r.width, r.height) // 3)
    draw_text(screen, relic_name[0], cx, cy, max(12, r.height // 2), DARK_TEXT, center=True, bold=True)


def draw_potion_icon(screen, potion_id, rect, color, hovered=False):
    r = pygame.Rect(rect)
    pygame.draw.rect(screen, PANEL_LIGHT if hovered else (24, 28, 40), r, border_radius=8)
    pygame.draw.rect(screen, GOLD if hovered else PANEL_BORDER, r, 2, border_radius=8)
    if potion_id is None:
        draw_text(screen, "空", r.centerx, r.centery, 12, (95, 102, 118), center=True)
        return
    cx, cy = r.centerx, r.centery + 2
    pygame.draw.rect(screen, (205, 215, 230), (cx - 4, cy - 13, 8, 6), border_radius=2)
    pygame.draw.circle(screen, color, (cx, cy + 2), 10)
    pygame.draw.circle(screen, TEXT, (cx - 3, cy - 1), 2)
