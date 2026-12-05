package com.svvisuals;

import com.svvisuals.config.SVConfig;
import com.svvisuals.cosmetics.CosmeticManager;
import com.svvisuals.gui.SVClickGuiScreen;
import com.svvisuals.render.WorldVisualRenderer;
import net.fabricmc.api.ClientModInitializer;
import net.fabricmc.fabric.api.client.event.lifecycle.v1.ClientTickEvents;
import net.fabricmc.fabric.api.client.keybinding.v1.KeyBindingHelper;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderEvents;
import net.minecraft.client.option.KeyBinding;
import net.minecraft.client.util.InputUtil;
import org.lwjgl.glfw.GLFW;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;

public class SVVisualsClient implements ClientModInitializer {
    public static final String MOD_ID = "svvisuals";
    public static final Logger LOGGER = LoggerFactory.getLogger("SV Visuals");
    public static KeyBinding openGuiKey;

    @Override
    public void onInitializeClient() {
        SVConfig.load();
        CosmeticManager.init();

        openGuiKey = KeyBindingHelper.registerKeyBinding(new KeyBinding(
                "key.svvisuals.open_gui",
                InputUtil.Type.KEYSYM,
                GLFW.GLFW_KEY_RIGHT_SHIFT,
                "category.svvisuals"
        ));

        ClientTickEvents.END_CLIENT_TICK.register(client -> {
            if (client.player != null && client.world != null) {
                WorldVisualRenderer.onTick(client);
            }
            while (openGuiKey.wasPressed()) {
                if (client.currentScreen == null) {
                    client.setScreen(new SVClickGuiScreen());
                }
            }
        });

        WorldRenderEvents.AFTER_TRANSLUCENT.register(WorldVisualRenderer::onWorldRender);
        LOGGER.info("SV Visuals 1.21.4 успешно загружен! Нажмите Right Shift для открытия меню.");
    }
}
