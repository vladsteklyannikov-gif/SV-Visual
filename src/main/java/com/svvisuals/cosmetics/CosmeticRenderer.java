package com.svvisuals.cosmetics;

import com.mojang.blaze3d.systems.RenderSystem;
import com.svvisuals.config.SVConfig;
import net.minecraft.client.render.*;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.entity.player.PlayerEntity;
import net.minecraft.util.math.MathHelper;
import net.minecraft.util.math.RotationAxis;
import org.joml.Matrix4f;

import java.awt.Color;

public class CosmeticRenderer {

    public static void renderPlayerCosmetics(PlayerEntity player, float tickDelta, MatrixStack matrices) {
        SVConfig cfg = SVConfig.INSTANCE;
        if (!cfg.cosmeticsEnabled) return;

        Color c1 = cfg.getPrimaryColor();
        Color c2 = cfg.getSecondaryColor();

        RenderSystem.enableBlend();
        RenderSystem.defaultBlendFunc();
        RenderSystem.disableCull();
        RenderSystem.setShader(GameRenderer::getPositionColorProgram);

        if (cfg.selectedHead > 0) {
            matrices.push();
            matrices.translate(0.0, player.isInSneakingPose() ? 1.52 : 1.82, 0.0);
            float yaw = MathHelper.lerp(tickDelta, player.prevHeadYaw, player.headYaw);
            float pitch = MathHelper.lerp(tickDelta, player.prevPitch, player.getPitch());
            matrices.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(-yaw));
            matrices.multiply(RotationAxis.POSITIVE_X.rotationDegrees(pitch));
            renderHeadCosmetic(matrices, cfg.selectedHead, c1, c2);
            matrices.pop();
        }

        if (cfg.selectedWings > 0) {
            matrices.push();
            matrices.translate(0.0, player.isInSneakingPose() ? 1.15 : 1.38, -0.16);
            float bodyYaw = MathHelper.lerp(tickDelta, player.prevBodyYaw, player.bodyYaw);
            matrices.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(-bodyYaw));
            if (player.isInSneakingPose()) {
                matrices.multiply(RotationAxis.POSITIVE_X.rotationDegrees(25.0f));
            }
            float flap = cfg.wingsAnimate
                    ? (float) Math.sin((player.age + tickDelta) * 0.22) * 22.0f + 18.0f
                    : 20.0f;
            renderWingsCosmetic(matrices, cfg.selectedWings, flap, c1, c2);
            matrices.pop();
        }

        if (cfg.selectedBackItem > 0) {
            matrices.push();
            matrices.translate(0.0, player.isInSneakingPose() ? 1.10 : 1.32, -0.18);
            float bodyYaw = MathHelper.lerp(tickDelta, player.prevBodyYaw, player.bodyYaw);
            matrices.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(-bodyYaw));
            if (player.isInSneakingPose()) {
                matrices.multiply(RotationAxis.POSITIVE_X.rotationDegrees(25.0f));
            }
            renderBackCosmetic(matrices, cfg.selectedBackItem, c1, c2);
            matrices.pop();
        }

        RenderSystem.enableCull();
        RenderSystem.disableBlend();
    }

    private static void renderHeadCosmetic(MatrixStack matrices, int type, Color c1, Color c2) {
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.QUADS, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();

        switch (type) {
            case 1 -> {
                float r = 0.27f;
                for (int i = 0; i < 8; i++) {
                    double a1 = (Math.PI * 2 * i) / 8.0;
                    double a2 = (Math.PI * 2 * (i + 1)) / 8.0;
                    float x1 = (float) Math.cos(a1) * r, z1 = (float) Math.sin(a1) * r;
                    float x2 = (float) Math.cos(a2) * r, z2 = (float) Math.sin(a2) * r;
                    float xm = (float) Math.cos((a1 + a2) / 2) * (r + 0.03f);
                    float zm = (float) Math.sin((a1 + a2) / 2) * (r + 0.03f);
                    quad(buf, mat, x1, 0.0f, z1, x2, 0.0f, z2, xm, 0.22f, zm, x1, 0.12f, z1, c1, c2);
                }
            }
            case 2 -> {
                for (int side : new int[]{-1, 1}) {
                    drawBox(buf, mat, side * 0.24f, 0.02f, 0.0f, 0.06f, 0.14f, 0.06f, c1);
                    drawBox(buf, mat, side * 0.30f, 0.14f, -0.04f, 0.045f, 0.16f, 0.045f, c2);
                    drawBox(buf, mat, side * 0.33f, 0.28f, -0.08f, 0.03f, 0.14f, 0.03f, c1);
                }
            }
            case 3 -> {
                float yOff = 0.24f + (float) Math.sin(System.currentTimeMillis() * 0.004) * 0.025f;
                int segs = 16;
                float rIn = 0.20f, rOut = 0.26f;
                for (int i = 0; i < segs; i++) {
                    double a1 = (Math.PI * 2 * i) / segs;
                    double a2 = (Math.PI * 2 * (i + 1)) / segs;
                    quad(buf, mat,
                            (float) Math.cos(a1) * rIn, yOff, (float) Math.sin(a1) * rIn,
                            (float) Math.cos(a1) * rOut, yOff, (float) Math.sin(a1) * rOut,
                            (float) Math.cos(a2) * rOut, yOff, (float) Math.sin(a2) * rOut,
                            (float) Math.cos(a2) * rIn, yOff, (float) Math.sin(a2) * rIn,
                            c2, c1);
                }
            }
            case 4 -> {
                drawBox(buf, mat, 0.0f, 0.04f, 0.0f, 0.30f, 0.06f, 0.30f, c1);
                drawBox(buf, mat, 0.0f, 0.12f, 0.26f, 0.03f, 0.20f, 0.03f, c2);
                drawBox(buf, mat, -0.14f, 0.14f, 0.24f, 0.02f, 0.16f, 0.02f, c2);
                drawBox(buf, mat, 0.14f, 0.14f, 0.24f, 0.02f, 0.16f, 0.02f, c2);
            }
            case 5 -> {
                drawBox(buf, mat, 0.0f, 0.05f, 0.12f, 0.22f, 0.10f, 0.28f, c1);
                drawBox(buf, mat, -0.10f, 0.16f, -0.05f, 0.04f, 0.18f, 0.06f, c2);
                drawBox(buf, mat, 0.10f, 0.16f, -0.05f, 0.04f, 0.18f, 0.06f, c2);
                drawBox(buf, mat, -0.09f, 0.08f, 0.26f, 0.03f, 0.03f, 0.03f, Color.WHITE);
                drawBox(buf, mat, 0.09f, 0.08f, 0.26f, 0.03f, 0.03f, 0.03f, Color.WHITE);
            }
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
    }

    private static void renderWingsCosmetic(MatrixStack matrices, int type, float flapAngle, Color c1, Color c2) {
        for (int side : new int[]{-1, 1}) {
            matrices.push();
            matrices.multiply(RotationAxis.POSITIVE_Y.rotationDegrees(side * flapAngle));
            BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.QUADS, VertexFormats.POSITION_COLOR);
            Matrix4f mat = matrices.peek().getPositionMatrix();

            float s = side;
            if (type == 1) {
                quad(buf, mat, 0, 0.10f, 0, s * 0.55f, 0.42f, -0.08f, s * 0.95f, 0.15f, -0.14f, s * 0.42f, -0.22f, -0.05f, c1, c2);
                quad(buf, mat, 0, -0.05f, 0, s * 0.42f, -0.22f, -0.05f, s * 0.72f, -0.45f, -0.10f, 0, -0.25f, 0, c2, c1);
            } else if (type == 2) {
                for (int k = 0; k < 4; k++) {
                    float yTop = 0.28f - k * 0.14f;
                    float len = 0.85f - k * 0.12f;
                    quad(buf, mat, s * 0.05f, yTop, 0, s * len, yTop + 0.12f, -0.05f, s * (len - 0.10f), yTop + 0.02f, -0.05f, s * 0.05f, yTop - 0.07f, 0, c1, c2);
                }
            } else {
                quad(buf, mat, 0, 0.15f, 0, s * 0.50f, 0.45f, -0.06f, s * 1.05f, 0.22f, -0.12f, s * 0.55f, -0.10f, -0.05f, c1, c2);
                quad(buf, mat, 0, 0.0f, 0, s * 0.55f, -0.10f, -0.05f, s * 0.85f, -0.42f, -0.09f, s * 0.15f, -0.35f, -0.02f, c2, c1);
            }

            BufferRenderer.drawWithGlobalProgram(buf.end());
            matrices.pop();
        }
    }

    private static void renderBackCosmetic(MatrixStack matrices, int type, Color c1, Color c2) {
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.QUADS, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();

        switch (type) {
            case 1 -> {
                matrices.push();
                matrices.multiply(RotationAxis.POSITIVE_Z.rotationDegrees(38.0f));
                Matrix4f m1 = matrices.peek().getPositionMatrix();
                drawBox(buf, m1, 0, 0.42f, 0, 0.025f, 0.16f, 0.025f, c2);
                drawBox(buf, m1, 0, 0.33f, 0, 0.07f, 0.02f, 0.07f, Color.WHITE);
                drawBox(buf, m1, 0, -0.15f, 0, 0.032f, 0.46f, 0.014f, c1);
                matrices.pop();
            }
            case 2 -> {
                for (float ang : new float[]{-36.0f, 36.0f}) {
                    matrices.push();
                    matrices.multiply(RotationAxis.POSITIVE_Z.rotationDegrees(ang));
                    Matrix4f m2 = matrices.peek().getPositionMatrix();
                    drawBox(buf, m2, 0, 0.38f, -0.02f, 0.024f, 0.14f, 0.024f, c2);
                    drawBox(buf, m2, 0, -0.10f, -0.02f, 0.030f, 0.38f, 0.014f, c1);
                    matrices.pop();
                }
            }
            case 3 -> {
                matrices.push();
                matrices.multiply(RotationAxis.POSITIVE_Z.rotationDegrees(-32.0f));
                Matrix4f m3 = matrices.peek().getPositionMatrix();
                drawBox(buf, m3, 0, -0.05f, -0.03f, 0.028f, 0.42f, 0.028f, new Color(180, 140, 90));
                drawBox(buf, m3, 0, 0.36f, -0.03f, 0.13f, 0.13f, 0.13f, c1);
                drawBox(buf, m3, 0, 0.36f, -0.03f, 0.16f, 0.04f, 0.16f, c2);
                matrices.pop();
            }
            case 4 -> {
                drawBox(buf, mat, 0, -0.02f, -0.10f, 0.22f, 0.28f, 0.11f, new Color(22, 26, 38));
                drawBox(buf, mat, 0, 0.04f, -0.16f, 0.18f, 0.04f, 0.02f, c1);
                drawBox(buf, mat, 0, -0.10f, -0.16f, 0.18f, 0.04f, 0.02f, c2);
            }
            case 5 -> {
                drawBox(buf, mat, 0, -0.02f, -0.11f, 0.24f, 0.30f, 0.12f, new Color(45, 55, 48));
                drawBox(buf, mat, 0, -0.14f, -0.17f, 0.18f, 0.10f, 0.05f, new Color(75, 90, 78));
                drawBox(buf, mat, 0.15f, 0.02f, -0.11f, 0.05f, 0.18f, 0.07f, c1);
            }
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
    }

    private static void quad(BufferBuilder buf, Matrix4f mat,
                             float x1, float y1, float z1,
                             float x2, float y2, float z2,
                             float x3, float y3, float z3,
                             float x4, float y4, float z4,
                             Color cStart, Color cEnd) {
        buf.vertex(mat, x1, y1, z1).color(cStart.getRed(), cStart.getGreen(), cStart.getBlue(), 215);
        buf.vertex(mat, x2, y2, z2).color(cStart.getRed(), cStart.getGreen(), cStart.getBlue(), 215);
        buf.vertex(mat, x3, y3, z3).color(cEnd.getRed(), cEnd.getGreen(), cEnd.getBlue(), 215);
        buf.vertex(mat, x4, y4, z4).color(cEnd.getRed(), cEnd.getGreen(), cEnd.getBlue(), 215);
    }

    private static void drawBox(BufferBuilder buf, Matrix4f mat, float cx, float cy, float cz, float rx, float ry, float rz, Color c) {
        float x0 = cx - rx, x1 = cx + rx;
        float y0 = cy - ry, y1 = cy + ry;
        float z0 = cz - rz, z1 = cz + rz;
        quad(buf, mat, x0, y0, z1, x1, y0, z1, x1, y1, z1, x0, y1, z1, c, c);
        quad(buf, mat, x1, y0, z0, x0, y0, z0, x0, y1, z0, x1, y1, z0, c, c);
        quad(buf, mat, x0, y0, z0, x0, y0, z1, x0, y1, z1, x0, y1, z0, c, c);
        quad(buf, mat, x1, y0, z1, x1, y0, z0, x1, y1, z0, x1, y1, z1, c, c);
        quad(buf, mat, x0, y1, z1, x1, y1, z1, x1, y1, z0, x0, y1, z0, c, c);
        quad(buf, mat, x0, y0, z0, x1, y0, z0, x1, y0, z1, x0, y0, z1, c, c);
    }
}
