package com.svvisuals.gui;

import com.svvisuals.config.SVConfig;
import com.svvisuals.cosmetics.CosmeticManager;
import net.minecraft.client.gui.DrawContext;
import net.minecraft.client.gui.screen.Screen;
import net.minecraft.text.Text;

import java.awt.Color;
import java.util.ArrayList;
import java.util.List;
import java.util.function.BooleanSupplier;
import java.util.function.Consumer;

public class SVClickGuiScreen extends Screen {

    private int activeCategory = 0;
    private final String[] categories = {
            "Combat Visuals",
            "Player & Camera",
            "World & Sky",
            "HUD & Interface",
            "3D Cosmetics",
            "Themes & Style"
    };

    private record ToggleItem(String name, String desc, BooleanSupplier getter, Consumer<Boolean> setter) {}
    private record CycleItem(String name, String valueText, Runnable onClick) {}

    public SVClickGuiScreen() {
        super(Text.literal("SV Visuals ClickGUI"));
    }

    @Override
    public void render(DrawContext ctx, int mouseX, int mouseY, float delta) {
        this.renderBackground(ctx, mouseX, mouseY, delta);
        SVConfig cfg = SVConfig.INSTANCE;
        Color c1 = cfg.getPrimaryColor();
        int accent = (0xFF << 24) | (c1.getRed() << 16) | (c1.getGreen() << 8) | c1.getBlue();

        int guiW = 460;
        int guiH = 290;
        int gx = (this.width - guiW) / 2;
        int gy = (this.height - guiH) / 2;

        ctx.fill(gx, gy, gx + guiW, gy + guiH, 0xE60B0E14);
        ctx.fill(gx, gy, gx + guiW, gy + 2, accent);

        int sideW = 135;
        ctx.fill(gx, gy + 2, gx + sideW, gy + guiH, 0xFF10141D);
        ctx.drawTextWithShadow(this.textRenderer, "SV VISUALS", gx + 16, gy + 16, accent);
        ctx.drawTextWithShadow(this.textRenderer, "1.21.4 EDITION", gx + 16, gy + 28, 0xFF64748B);

        for (int i = 0; i < categories.length; i++) {
            int cy = gy + 54 + i * 32;
            boolean sel = (i == activeCategory);
            if (sel) {
                ctx.fill(gx + 8, cy, gx + sideW - 8, cy + 24, 0x33FFFFFF);
                ctx.fill(gx + 8, cy, gx + 11, cy + 24, accent);
            }
            ctx.drawTextWithShadow(this.textRenderer, categories[i], gx + 18, cy + 8, sel ? 0xFFFFFFFF : 0xFF94A3B8);
        }

        int contentX = gx + sideW + 16;
        int contentY = gy + 18;
        int contentW = guiW - sideW - 32;

        ctx.drawTextWithShadow(this.textRenderer, categories[activeCategory].toUpperCase(), contentX, contentY, 0xFFFFFFFF);
        ctx.drawTextWithShadow(this.textRenderer, "Нажмите ЛКМ для переключения | Right Shift — закрыть", contentX, contentY + 12, 0xFF64748B);

        List<ToggleItem> toggles = getTogglesForCategory(activeCategory, cfg);
        List<CycleItem> cycles = getCyclesForCategory(activeCategory, cfg);

        int itemY = contentY + 32;
        for (ToggleItem item : toggles) {
            boolean enabled = item.getter.getAsBoolean();
            ctx.fill(contentX, itemY, contentX + contentW, itemY + 28, 0xFF151A24);
            if (enabled) {
                ctx.fill(contentX, itemY, contentX + 3, itemY + 28, accent);
            }
            ctx.drawTextWithShadow(this.textRenderer, item.name, contentX + 10, itemY + 5, 0xFFF8FAFC);
            ctx.drawTextWithShadow(this.textRenderer, item.desc, contentX + 10, itemY + 16, 0xFF64748B);

            String stateTxt = enabled ? "ON" : "OFF";
            int pillW = 34;
            int px = contentX + contentW - pillW - 8;
            ctx.fill(px, itemY + 6, px + pillW, itemY + 22, enabled ? accent : 0xFF1E293B);
            ctx.drawText(this.textRenderer, stateTxt, px + (pillW - this.textRenderer.getWidth(stateTxt)) / 2, itemY + 10, enabled ? 0xFF090B10 : 0xFF94A3B8, false);
            itemY += 32;
        }

        for (CycleItem cyc : cycles) {
            ctx.fill(contentX, itemY, contentX + contentW, itemY + 28, 0xFF151A24);
            ctx.fill(contentX, itemY, contentX + 3, itemY + 28, accent);
            ctx.drawTextWithShadow(this.textRenderer, cyc.name, contentX + 10, itemY + 10, 0xFFF8FAFC);

            int valW = this.textRenderer.getWidth(cyc.valueText) + 14;
            int vx = contentX + contentW - valW - 8;
            ctx.fill(vx, itemY + 6, vx + valW, itemY + 22, 0xFF1E293B);
            ctx.drawTextWithShadow(this.textRenderer, cyc.valueText, vx + 7, itemY + 10, accent);
            itemY += 32;
        }

        super.render(ctx, mouseX, mouseY, delta);
    }

    @Override
    public boolean mouseClicked(double mouseX, double mouseY, int button) {
        SVConfig cfg = SVConfig.INSTANCE;
        int guiW = 460;
        int guiH = 290;
        int gx = (this.width - guiW) / 2;
        int gy = (this.height - guiH) / 2;
        int sideW = 135;

        for (int i = 0; i < categories.length; i++) {
            int cy = gy + 54 + i * 32;
            if (mouseX >= gx + 8 && mouseX <= gx + sideW - 8 && mouseY >= cy && mouseY <= cy + 24) {
                activeCategory = i;
                return true;
            }
        }

        int contentX = gx + sideW + 16;
        int contentY = gy + 18;
        int contentW = guiW - sideW - 32;
        int itemY = contentY + 32;

        for (ToggleItem item : getTogglesForCategory(activeCategory, cfg)) {
            if (mouseX >= contentX && mouseX <= contentX + contentW && mouseY >= itemY && mouseY <= itemY + 28) {
                item.setter.accept(!item.getter.getAsBoolean());
                SVConfig.save();
                return true;
            }
            itemY += 32;
        }

        for (CycleItem cyc : getCyclesForCategory(activeCategory, cfg)) {
            if (mouseX >= contentX && mouseX <= contentX + contentW && mouseY >= itemY && mouseY <= itemY + 28) {
                cyc.onClick.run();
                SVConfig.save();
                return true;
            }
            itemY += 32;
        }

        return super.mouseClicked(mouseX, mouseY, button);
    }

    private List<ToggleItem> getTogglesForCategory(int cat, SVConfig cfg) {
        List<ToggleItem> list = new ArrayList<>();
        switch (cat) {
            case 0 -> {
                list.add(new ToggleItem("TargetESP", "Неоновые орбитальные кольца вокруг цели", () -> cfg.targetEsp, v -> cfg.targetEsp = v));
                list.add(new ToggleItem("TargetHUD", "Карточка с HP и полоской здоровья врага", () -> cfg.targetHud, v -> cfg.targetHud = v));
                list.add(new ToggleItem("HitParticles", "Искры и частицы при ударах в бою", () -> cfg.hitParticles, v -> cfg.hitParticles = v));
                list.add(new ToggleItem("TotemPop FX", "Визуальный эффект срабатывания тотема", () -> cfg.totemPopParticles, v -> cfg.totemPopParticles = v));
            }
            case 1 -> {
                list.add(new ToggleItem("ChinaHat", "Неоновый конус над головой от 3-го лица", () -> cfg.chinaHat, v -> cfg.chinaHat = v));
                list.add(new ToggleItem("JumpCircles", "Расходящиеся кольца под ногами при прыжке", () -> cfg.jumpCircles, v -> cfg.jumpCircles = v));
                list.add(new ToggleItem("Trails", "Светящийся неоновый шлейф за игроком", () -> cfg.trails, v -> cfg.trails = v));
                list.add(new ToggleItem("ViewModel", "Кастомная позиция и размер рук / меча", () -> cfg.viewModel, v -> cfg.viewModel = v));
                list.add(new ToggleItem("NoHurtCam", "Отключить тряску камеры при получении урона", () -> cfg.noHurtCam, v -> cfg.noHurtCam = v));
            }
            case 2 -> {
                list.add(new ToggleItem("Custom Time", "Клиентское время суток (ночь / закат)", () -> cfg.customTime, v -> cfg.customTime = v));
                list.add(new ToggleItem("FullBright", "Максимальная яркость в пещерах и ночью", () -> cfg.fullBright, v -> cfg.fullBright = v));
                list.add(new ToggleItem("Particles Aura", "Парящие неоновые частицы вокруг игрока", () -> cfg.particlesAura, v -> cfg.particlesAura = v));
            }
            case 3 -> {
                list.add(new ToggleItem("Watermark", "Верхняя панель SV VISUALS + FPS", () -> cfg.watermark, v -> cfg.watermark = v));
                list.add(new ToggleItem("Keystrokes", "Отображение нажатий WASD, LMB, RMB, SPACE", () -> cfg.keystrokes, v -> cfg.keystrokes = v));
                list.add(new ToggleItem("ArmorHUD", "Отображение прочности брони возле хотбара", () -> cfg.armorHud, v -> cfg.armorHud = v));
                list.add(new ToggleItem("Coords & Speed", "Координаты XYZ и скорость в блоках/сек", () -> cfg.coordsHud, v -> cfg.coordsHud = v));
            }
            case 4 -> {
                list.add(new ToggleItem("3D Cosmetics", "Включить 3D-модели косметики на персонаже", () -> cfg.cosmeticsEnabled, v -> cfg.cosmeticsEnabled = v));
                list.add(new ToggleItem("Wings Animation", "Плавные взмахи крыльев в движении и полёте", () -> cfg.wingsAnimate, v -> cfg.wingsAnimate = v));
            }
            case 5 -> {
                list.add(new ToggleItem("Rainbow RGB Mode", "Плавный перелив всех цветов в радугу", () -> cfg.rainbowMode, v -> cfg.rainbowMode = v));
            }
        }
        return list;
    }

    private List<CycleItem> getCyclesForCategory(int cat, SVConfig cfg) {
        List<CycleItem> list = new ArrayList<>();
        if (cat == 4) {
            list.add(new CycleItem("Голова (Head)", CosmeticManager.HEADS.get(cfg.selectedHead),
                    () -> cfg.selectedHead = (cfg.selectedHead + 1) % CosmeticManager.HEADS.size()));
            list.add(new CycleItem("Крылья (Wings)", CosmeticManager.WINGS.get(cfg.selectedWings),
                    () -> cfg.selectedWings = (cfg.selectedWings + 1) % CosmeticManager.WINGS.size()));
            list.add(new CycleItem("Спина (Мечи / Булава / Рюкзак)", CosmeticManager.BACK_ITEMS.get(cfg.selectedBackItem),
                    () -> cfg.selectedBackItem = (cfg.selectedBackItem + 1) % CosmeticManager.BACK_ITEMS.size()));
        } else if (cat == 5) {
            list.add(new CycleItem("Цветовая палитра", cfg.getThemeName(),
                    () -> cfg.themeIndex = (cfg.themeIndex + 1) % 5));
        } else if (cat == 1) {
            list.add(new CycleItem("Масштаб рук (ViewModel)", String.format("%.2fx", cfg.handScale),
                    () -> cfg.handScale = cfg.handScale >= 1.15f ? 0.75f : cfg.handScale + 0.10f));
        }
        return list;
    }

    @Override
    public boolean shouldPause() {
        return false;
    }
}
