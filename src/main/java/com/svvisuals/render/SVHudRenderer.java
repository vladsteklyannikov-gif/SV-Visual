package com.svvisuals.render;

import com.svvisuals.config.SVConfig;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.font.TextRenderer;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.entity.LivingEntity;
import net.minecraft.item.ItemStack;
import net.minecraft.util.math.MathHelper;

import java.awt.Color;

public class SVHudRenderer {

    public static void renderHud(DrawContext ctx, float tickDelta) {
        MinecraftClient mc = MinecraftClient.getInstance();
        if (mc.player == null || mc.options.hudHidden) return;

        SVConfig cfg = SVConfig.INSTANCE;
        TextRenderer tr = mc.textRenderer;
        Color c1 = cfg.getPrimaryColor();
        int accent = (0xFF << 24) | (c1.getRed() << 16) | (c1.getGreen() << 8) | c1.getBlue();
        int bg = 0xB80D1017;

        if (cfg.watermark) {
            String title = "SV VISUALS";
            String info = " | 1.21.4 | " + mc.getCurrentFps() + " FPS | " + mc.player.getName().getString();
            int w = tr.getWidth(title + info) + 16;
            ctx.fill(8, 8, 8 + w, 26, bg);
            ctx.fill(8, 8, 8 + w, 10, accent);
            ctx.drawTextWithShadow(tr, title, 14, 14, accent);
            ctx.drawTextWithShadow(tr, info, 14 + tr.getWidth(title), 14, 0xFFE2E8F0);
        }

        if (cfg.coordsHud) {
            int h = mc.getWindow().getScaledHeight();
            double speed = Math.hypot(mc.player.getX() - mc.player.prevX, mc.player.getZ() - mc.player.prevZ) * 20.0;
            String posStr = String.format("XYZ: %.1f / %.1f / %.1f  |  %.1f b/s",
                    mc.player.getX(), mc.player.getY(), mc.player.getZ(), speed);
            int w = tr.getWidth(posStr) + 14;
            ctx.fill(8, h - 24, 8 + w, h - 8, bg);
            ctx.fill(8, h - 24, 10, h - 8, accent);
            ctx.drawTextWithShadow(tr, posStr, 15, h - 20, 0xFFF8FAFC);
        }

        if (cfg.keystrokes) {
            int kx = 8;
            int ky = 34;
            drawKey(ctx, tr, "W", kx + 22, ky, 20, 20, mc.options.forwardKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "A", kx, ky + 22, 20, 20, mc.options.leftKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "S", kx + 22, ky + 22, 20, 20, mc.options.backKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "D", kx + 44, ky + 22, 20, 20, mc.options.rightKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "LMB", kx, ky + 44, 31, 18, mc.options.attackKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "RMB", kx + 33, ky + 44, 31, 18, mc.options.useKey.isPressed(), accent, bg);
            drawKey(ctx, tr, "SPACE", kx, ky + 64, 64, 16, mc.options.jumpKey.isPressed(), accent, bg);
        }

        if (cfg.armorHud) {
            int sw = mc.getWindow().getScaledWidth();
            int sh = mc.getWindow().getScaledHeight();
            int ax = sw / 2 + 98;
            int ay = sh - 22;
            for (ItemStack stack : mc.player.getArmorItems()) {
                if (!stack.isEmpty()) {
                    ctx.drawItem(stack, ax, ay);
                    ctx.drawStackOverlay(tr, stack, ax, ay);
                    ax += 18;
                }
            }
        }

        LivingEntity target = WorldVisualRenderer.getCurrentTarget();
        if (cfg.targetHud && target != null && target.isAlive()) {
            int sw = mc.getWindow().getScaledWidth();
            int sh = mc.getWindow().getScaledHeight();
            int tx = sw / 2 + 18;
            int ty = sh / 2 + 14;
            int cardW = 135;
            int cardH = 38;

            ctx.fill(tx, ty, tx + cardW, ty + cardH, 0xCC0F131C);
            ctx.fill(tx, ty, tx + cardW, ty + 2, accent);

            String name = target.getName().getString();
            if (name.length() > 16) name = name.substring(0, 16) + "..";
            ctx.drawTextWithShadow(tr, name, tx + 8, ty + 7, 0xFFFFFFFF);

            float hp = MathHelper.clamp(target.getHealth(), 0, target.getMaxHealth());
            float maxHp = Math.max(1.0f, target.getMaxHealth());
            float ratio = hp / maxHp;
            String hpText = String.format("%.1f HP", hp);
            ctx.drawTextWithShadow(tr, hpText, tx + 8, ty + 18, 0xFF94A3B8);

            int barX = tx + 8;
            int barY = ty + 29;
            int barW = cardW - 16;
            ctx.fill(barX, barY, barX + barW, barY + 4, 0xFF1E293B);
            ctx.fill(barX, barY, barX + (int) (barW * ratio), barY + 4, accent);
        }
    }

    private static void drawKey(DrawContext ctx, TextRenderer tr, String label, int x, int y, int w, int h, boolean pressed, int accent, int bg) {
        ctx.fill(x, y, x + w, y + h, pressed ? accent : bg);
        int textColor = pressed ? 0xFF090B10 : 0xFFE2E8F0;
        int tw = tr.getWidth(label);
        ctx.drawText(tr, label, x + (w - tw) / 2, y + (h - 8) / 2, textColor, !pressed);
    }
}
