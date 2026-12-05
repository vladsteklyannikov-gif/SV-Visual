package com.svvisuals.render;

import com.mojang.blaze3d.systems.RenderSystem;
import com.svvisuals.config.SVConfig;
import net.fabricmc.fabric.api.client.rendering.v1.WorldRenderContext;
import net.minecraft.client.MinecraftClient;
import net.minecraft.client.render.*;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.entity.LivingEntity;
import net.minecraft.util.hit.EntityHitResult;
import net.minecraft.util.math.MathHelper;
import net.minecraft.util.math.Vec3d;
import org.joml.Matrix4f;

import java.awt.Color;
import java.util.ArrayList;
import java.util.Iterator;
import java.util.List;

public class WorldVisualRenderer {

    private static class JumpCircle {
        final Vec3d pos;
        final long createdAt;
        JumpCircle(Vec3d pos) {
            this.pos = pos;
            this.createdAt = System.currentTimeMillis();
        }
    }

    private static class TrailPoint {
        final Vec3d pos;
        final long time;
        TrailPoint(Vec3d pos) {
            this.pos = pos;
            this.time = System.currentTimeMillis();
        }
    }

    private static final List<JumpCircle> JUMP_CIRCLES = new ArrayList<>();
    private static final List<TrailPoint> TRAIL_POINTS = new ArrayList<>();
    private static boolean wasOnGround = true;
    private static LivingEntity lastTarget = null;
    private static long lastTargetTime = 0L;

    public static LivingEntity getCurrentTarget() {
        if (lastTarget != null && (!lastTarget.isAlive() || System.currentTimeMillis() - lastTargetTime > 4000L)) {
            lastTarget = null;
        }
        return lastTarget;
    }

    public static void onTick(MinecraftClient mc) {
        SVConfig cfg = SVConfig.INSTANCE;
        if (mc.player == null) return;

        boolean onGround = mc.player.isOnGround();
        if (wasOnGround && !onGround && mc.player.getVelocity().y > 0.05 && cfg.jumpCircles) {
            JUMP_CIRCLES.add(new JumpCircle(mc.player.getPos()));
        }
        wasOnGround = onGround;

        if (cfg.trails) {
            TRAIL_POINTS.add(new TrailPoint(mc.player.getPos().add(0, 0.15, 0)));
            TRAIL_POINTS.removeIf(p -> System.currentTimeMillis() - p.time > 900L);
        } else {
            TRAIL_POINTS.clear();
        }

        if (mc.crosshairTarget instanceof EntityHitResult ehr && ehr.getEntity() instanceof LivingEntity living && living != mc.player) {
            lastTarget = living;
            lastTargetTime = System.currentTimeMillis();
        }
    }

    public static void onWorldRender(WorldRenderContext context) {
        MinecraftClient mc = MinecraftClient.getInstance();
        if (mc.player == null || mc.world == null) return;

        SVConfig cfg = SVConfig.INSTANCE;
        MatrixStack matrices = context.matrixStack();
        Vec3d cam = context.camera().getPos();
        float tickDelta = context.tickCounter().getTickDelta(true);

        RenderSystem.enableBlend();
        RenderSystem.defaultBlendFunc();
        RenderSystem.disableCull();
        RenderSystem.setShader(GameRenderer::getPositionColorProgram);

        Color c1 = cfg.getPrimaryColor();
        Color c2 = cfg.getSecondaryColor();

        if (cfg.chinaHat && !mc.options.getPerspective().isFirstPerson()) {
            double px = MathHelper.lerp(tickDelta, mc.player.prevX, mc.player.getX()) - cam.x;
            double py = MathHelper.lerp(tickDelta, mc.player.prevY, mc.player.getY()) - cam.y + (mc.player.isInSneakingPose() ? 1.56 : 1.88);
            double pz = MathHelper.lerp(tickDelta, mc.player.prevZ, mc.player.getZ()) - cam.z;
            renderChinaHat(matrices, px, py, pz, c1, c2);
        }

        if (cfg.jumpCircles && !JUMP_CIRCLES.isEmpty()) {
            Iterator<JumpCircle> it = JUMP_CIRCLES.iterator();
            while (it.hasNext()) {
                JumpCircle jc = it.next();
                long age = System.currentTimeMillis() - jc.createdAt;
                if (age > 1100L) {
                    it.remove();
                    continue;
                }
                float progress = age / 1100.0f;
                float radius = 0.35f + progress * 1.45f;
                int alpha = (int) ((1.0f - progress) * 210);
                renderRing(matrices, jc.pos.x - cam.x, jc.pos.y - cam.y + 0.03, jc.pos.z - cam.z, radius, 0.08f, alpha, c1, c2);
            }
        }

        if (cfg.trails && TRAIL_POINTS.size() > 2 && !mc.options.getPerspective().isFirstPerson()) {
            renderTrail(matrices, cam, c1, c2);
        }

        LivingEntity target = getCurrentTarget();
        if (cfg.targetEsp && target != null && target.isAlive()) {
            double tx = MathHelper.lerp(tickDelta, target.prevX, target.getX()) - cam.x;
            double ty = MathHelper.lerp(tickDelta, target.prevY, target.getY()) - cam.y;
            double tz = MathHelper.lerp(tickDelta, target.prevZ, target.getZ()) - cam.z;
            float wave = (float) (Math.sin(System.currentTimeMillis() * 0.005) * 0.5 + 0.5) * target.getHeight();
            renderRing(matrices, tx, ty + wave, tz, target.getWidth() * 0.85f + 0.25f, 0.07f, 220, c1, c2);
            renderRing(matrices, tx, ty + (target.getHeight() - wave), tz, target.getWidth() * 0.85f + 0.25f, 0.07f, 180, c2, c1);
        }

        if (cfg.particlesAura && !mc.options.getPerspective().isFirstPerson()) {
            double px = MathHelper.lerp(tickDelta, mc.player.prevX, mc.player.getX()) - cam.x;
            double py = MathHelper.lerp(tickDelta, mc.player.prevY, mc.player.getY()) - cam.y;
            double pz = MathHelper.lerp(tickDelta, mc.player.prevZ, mc.player.getZ()) - cam.z;
            renderOrbitParticles(matrices, px, py, pz, c1, c2);
        }

        RenderSystem.enableCull();
        RenderSystem.disableBlend();
    }

    private static void renderChinaHat(MatrixStack matrices, double x, double y, double z, Color c1, Color c2) {
        matrices.push();
        matrices.translate(x, y, z);
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.TRIANGLE_FAN, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();

        buf.vertex(mat, 0.0f, 0.28f, 0.0f).color(c2.getRed(), c2.getGreen(), c2.getBlue(), 210);
        int segs = 32;
        float r = 0.56f;
        for (int i = 0; i <= segs; i++) {
            double ang = (Math.PI * 2 * i) / segs;
            buf.vertex(mat, (float) Math.cos(ang) * r, 0.0f, (float) Math.sin(ang) * r)
                    .color(c1.getRed(), c1.getGreen(), c1.getBlue(), 165);
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
        matrices.pop();
    }

    private static void renderRing(MatrixStack matrices, double x, double y, double z, float radius, float thickness, int alpha, Color c1, Color c2) {
        matrices.push();
        matrices.translate(x, y, z);
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.TRIANGLE_STRIP, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();

        int segs = 40;
        for (int i = 0; i <= segs; i++) {
            double ang = (Math.PI * 2 * i) / segs;
            float cos = (float) Math.cos(ang);
            float sin = (float) Math.sin(ang);
            Color mix = (i % 2 == 0) ? c1 : c2;
            buf.vertex(mat, cos * (radius - thickness), 0.0f, sin * (radius - thickness))
                    .color(mix.getRed(), mix.getGreen(), mix.getBlue(), alpha);
            buf.vertex(mat, cos * (radius + thickness), 0.0f, sin * (radius + thickness))
                    .color(mix.getRed(), mix.getGreen(), mix.getBlue(), 15);
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
        matrices.pop();
    }

    private static void renderTrail(MatrixStack matrices, Vec3d cam, Color c1, Color c2) {
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.TRIANGLE_STRIP, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();
        long now = System.currentTimeMillis();

        for (TrailPoint tp : TRAIL_POINTS) {
            float life = 1.0f - Math.min(1.0f, (now - tp.time) / 900.0f);
            int alpha = (int) (life * 170);
            float x = (float) (tp.pos.x - cam.x);
            float y = (float) (tp.pos.y - cam.y);
            float z = (float) (tp.pos.z - cam.z);
            buf.vertex(mat, x, y + 0.55f * life, z).color(c1.getRed(), c1.getGreen(), c1.getBlue(), alpha);
            buf.vertex(mat, x, y, z).color(c2.getRed(), c2.getGreen(), c2.getBlue(), 0);
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
    }

    private static void renderOrbitParticles(MatrixStack matrices, double x, double y, double z, Color c1, Color c2) {
        matrices.push();
        matrices.translate(x, y, z);
        BufferBuilder buf = Tessellator.getInstance().begin(VertexFormat.DrawMode.QUADS, VertexFormats.POSITION_COLOR);
        Matrix4f mat = matrices.peek().getPositionMatrix();
        double t = System.currentTimeMillis() * 0.0025;

        for (int i = 0; i < 12; i++) {
            double ang = t + (Math.PI * 2 * i) / 12.0;
            float px = (float) Math.cos(ang) * 0.95f;
            float pz = (float) Math.sin(ang) * 0.95f;
            float py = 0.4f + (float) Math.sin(t * 1.5 + i) * 0.55f + 0.45f;
            Color col = (i % 2 == 0) ? c1 : c2;
            float s = 0.035f;
            buf.vertex(mat, px - s, py - s, pz).color(col.getRed(), col.getGreen(), col.getBlue(), 230);
            buf.vertex(mat, px + s, py - s, pz).color(col.getRed(), col.getGreen(), col.getBlue(), 230);
            buf.vertex(mat, px + s, py + s, pz).color(col.getRed(), col.getGreen(), col.getBlue(), 230);
            buf.vertex(mat, px - s, py + s, pz).color(col.getRed(), col.getGreen(), col.getBlue(), 230);
        }
        BufferRenderer.drawWithGlobalProgram(buf.end());
        matrices.pop();
    }
}
