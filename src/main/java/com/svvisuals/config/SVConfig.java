package com.svvisuals.config;

import com.google.gson.Gson;
import com.google.gson.GsonBuilder;
import net.fabricmc.loader.api.FabricLoader;

import java.awt.Color;
import java.io.File;
import java.io.FileReader;
import java.io.FileWriter;

public class SVConfig {
    private static final Gson GSON = new GsonBuilder().setPrettyPrinting().create();
    private static final File CONFIG_FILE = new File(FabricLoader.getInstance().getConfigDir().toFile(), "svvisuals.json");

    public static SVConfig INSTANCE = new SVConfig();

    public int themeIndex = 0;
    public boolean rainbowMode = false;
    public float glowIntensity = 0.85f;

    public boolean targetEsp = true;
    public int targetEspMode = 0;
    public boolean targetHud = true;
    public boolean hitParticles = true;
    public boolean hitColor = true;
    public boolean totemPopParticles = true;

    public boolean chinaHat = true;
    public boolean jumpCircles = true;
    public boolean trails = true;
    public boolean viewModel = true;
    public float handX = 0.08f;
    public float handY = -0.05f;
    public float handZ = -0.12f;
    public float handScale = 0.90f;
    public float swingSpeed = 1.15f;
    public boolean noHurtCam = true;
    public boolean aspectRatio = false;
    public float aspectValue = 1.77f;

    public boolean customTime = false;
    public int worldTime = 18000;
    public boolean customFog = true;
    public boolean fullBright = true;
    public boolean particlesAura = true;

    public boolean watermark = true;
    public boolean keystrokes = true;
    public boolean armorHud = true;
    public boolean potionHud = true;
    public boolean fpsCounter = true;
    public boolean coordsHud = true;

    public boolean cosmeticsEnabled = true;
    public int selectedHead = 1;
    public int selectedWings = 1;
    public int selectedBackItem = 1;
    public boolean wingsAnimate = true;
    public boolean cosmeticParticles = true;

    public static void load() {
        if (CONFIG_FILE.exists()) {
            try (FileReader reader = new FileReader(CONFIG_FILE)) {
                SVConfig loaded = GSON.fromJson(reader, SVConfig.class);
                if (loaded != null) {
                    INSTANCE = loaded;
                }
            } catch (Exception e) {
                e.printStackTrace();
            }
        } else {
            save();
        }
    }

    public static void save() {
        try (FileWriter writer = new FileWriter(CONFIG_FILE)) {
            GSON.toJson(INSTANCE, writer);
        } catch (Exception e) {
            e.printStackTrace();
        }
    }

    public Color getPrimaryColor() {
        if (rainbowMode) {
            float hue = (System.currentTimeMillis() % 4000L) / 4000.0f;
            return Color.getHSBColor(hue, 0.85f, 1.0f);
        }
        return switch (themeIndex) {
            case 1 -> new Color(244, 63, 94);
            case 2 -> new Color(56, 189, 248);
            case 3 -> new Color(16, 185, 129);
            case 4 -> new Color(245, 158, 11);
            default -> new Color(168, 85, 247);
        };
    }

    public Color getSecondaryColor() {
        if (rainbowMode) {
            float hue = ((System.currentTimeMillis() + 1200L) % 4000L) / 4000.0f;
            return Color.getHSBColor(hue, 0.80f, 1.0f);
        }
        return switch (themeIndex) {
            case 1 -> new Color(251, 146, 60);
            case 2 -> new Color(129, 140, 248);
            case 3 -> new Color(52, 211, 153);
            case 4 -> new Color(253, 224, 71);
            default -> new Color(236, 72, 153);
        };
    }

    public String getThemeName() {
        return switch (themeIndex) {
            case 1 -> "Crimson Pulse";
            case 2 -> "Ice Cyan";
            case 3 -> "Emerald Toxic";
            case 4 -> "Gold Sunset";
            default -> "Cyber Violet";
        };
    }
}
