package com.svvisuals.mixin;

import com.svvisuals.config.SVConfig;
import net.minecraft.client.network.AbstractClientPlayerEntity;
import net.minecraft.client.render.VertexConsumerProvider;
import net.minecraft.client.render.item.HeldItemRenderer;
import net.minecraft.client.util.math.MatrixStack;
import net.minecraft.item.ItemStack;
import net.minecraft.util.Arm;
import net.minecraft.util.Hand;
import org.spongepowered.asm.mixin.Mixin;
import org.spongepowered.asm.mixin.injection.At;
import org.spongepowered.asm.mixin.injection.Inject;
import org.spongepowered.asm.mixin.injection.callback.CallbackInfo;

@Mixin(HeldItemRenderer.class)
public class HeldItemRendererMixin {
    @Inject(method = "renderFirstPersonItem", at = @At("HEAD"))
    private void onRenderFirstPersonItem(AbstractClientPlayerEntity player, float tickDelta, float pitch, Hand hand,
                                         float swingProgress, ItemStack item, float equipProgress,
                                         MatrixStack matrices, VertexConsumerProvider vertexConsumers, int light, CallbackInfo ci) {
        SVConfig cfg = SVConfig.INSTANCE;
        if (cfg.viewModel) {
            float sign = (player.getMainArm() == Arm.RIGHT && hand == Hand.MAIN_HAND) ? 1.0f : -1.0f;
            matrices.translate(cfg.handX * sign, cfg.handY, cfg.handZ);
            matrices.scale(cfg.handScale, cfg.handScale, cfg.handScale);
        }
    }
}
