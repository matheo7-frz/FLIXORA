package com.math0235.flixora;

import android.content.Context;
import android.opengl.GLES20;

import androidx.media3.common.VideoFrameProcessingException;
import androidx.media3.common.util.GlProgram;
import androidx.media3.common.util.GlUtil;
import androidx.media3.common.util.Size;
import androidx.media3.effect.BaseGlShaderProgram;
import androidx.media3.effect.GlEffect;
import androidx.media3.effect.GlShaderProgram;

/**
 * IA d'image de FLIXORA : pour les vidéos en basse qualité (720p ou moins), agrandit l'image
 * avec un filtre bicubique (plus net que l'agrandissement normal du téléphone) puis renforce
 * les détails sans créer de halos (netteté adaptative au contraste).
 * Tout se fait sur la carte graphique du téléphone, pendant la lecture : le fichier n'est jamais modifié.
 */
public final class FxSharpen implements GlEffect {

    final float scale;     // agrandissement (1 = même taille)
    final float strength;  // 0..1

    FxSharpen(float scale, float strength) {
        this.scale = scale;
        this.strength = strength;
    }

    @Override
    public GlShaderProgram toGlShaderProgram(Context context, boolean useHdr) throws VideoFrameProcessingException {
        return new Program(useHdr, scale, strength);
    }

    static final String VERTEX =
            "attribute vec4 aFramePosition;\n" +
            "varying vec2 vUv;\n" +
            "void main() {\n" +
            "  gl_Position = aFramePosition;\n" +
            "  vUv = aFramePosition.xy * 0.5 + 0.5;\n" +
            "}\n";

    static final String FRAGMENT =
            "precision highp float;\n" +
            "uniform sampler2D uTexSampler;\n" +
            "uniform vec2 uTexel;\n" +        // taille d'un pixel de la vidéo d'origine
            "uniform float uSharp;\n" +
            "varying vec2 vUv;\n" +
            // bicubique Catmull-Rom en 9 lectures (les lectures bilinéaires font le reste)
            "vec3 bicubic(vec2 uv) {\n" +
            "  vec2 texSize = 1.0 / uTexel;\n" +
            "  vec2 p = uv * texSize;\n" +
            "  vec2 c = floor(p - 0.5) + 0.5;\n" +
            "  vec2 f = p - c;\n" +
            "  vec2 w0 = f * (-0.5 + f * (1.0 - 0.5 * f));\n" +
            "  vec2 w1 = 1.0 + f * f * (-2.5 + 1.5 * f);\n" +
            "  vec2 w2 = f * (0.5 + f * (2.0 - 1.5 * f));\n" +
            "  vec2 w3 = f * f * (-0.5 + 0.5 * f);\n" +
            "  vec2 w12 = w1 + w2;\n" +
            "  vec2 o12 = w2 / w12;\n" +
            "  vec2 t0 = (c - 1.0) * uTexel;\n" +
            "  vec2 t3 = (c + 2.0) * uTexel;\n" +
            "  vec2 t12 = (c + o12) * uTexel;\n" +
            "  vec3 r = vec3(0.0);\n" +
            "  r += texture2D(uTexSampler, vec2(t0.x, t0.y)).rgb * w0.x * w0.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t12.x, t0.y)).rgb * w12.x * w0.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t3.x, t0.y)).rgb * w3.x * w0.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t0.x, t12.y)).rgb * w0.x * w12.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t12.x, t12.y)).rgb * w12.x * w12.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t3.x, t12.y)).rgb * w3.x * w12.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t0.x, t3.y)).rgb * w0.x * w3.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t12.x, t3.y)).rgb * w12.x * w3.y;\n" +
            "  r += texture2D(uTexSampler, vec2(t3.x, t3.y)).rgb * w3.x * w3.y;\n" +
            "  return r;\n" +
            "}\n" +
            "void main() {\n" +
            "  vec3 e = clamp(bicubic(vUv), 0.0, 1.0);\n" +
            "  vec3 a = texture2D(uTexSampler, vUv + vec2(0.0, -uTexel.y)).rgb;\n" +
            "  vec3 b = texture2D(uTexSampler, vUv + vec2(-uTexel.x, 0.0)).rgb;\n" +
            "  vec3 d = texture2D(uTexSampler, vUv + vec2(uTexel.x, 0.0)).rgb;\n" +
            "  vec3 g = texture2D(uTexSampler, vUv + vec2(0.0, uTexel.y)).rgb;\n" +
            // netteté adaptative : forte sur les zones douces, faible sur les bords déjà nets (pas de halo)
            "  vec3 mn = min(min(min(a, b), min(d, g)), e);\n" +
            "  vec3 mx = max(max(max(a, b), max(d, g)), e);\n" +
            "  vec3 amp = sqrt(clamp(min(mn, 1.0 - mx) / max(mx, 0.0001), 0.0, 1.0));\n" +
            "  vec3 w = -amp * mix(0.08, 0.2, uSharp);\n" +
            "  vec3 o = (e + (a + b + d + g) * w) / (1.0 + 4.0 * w);\n" +
            // couleurs un peu plus vives et noirs plus profonds, comme une vraie image HD (léger, pas « dégueulasse »)
            "  float l = dot(o, vec3(0.2126, 0.7152, 0.0722));\n" +
            "  o = mix(vec3(l), o, 1.07);\n" +
            "  o = (o - 0.5) * 1.04 + 0.5;\n" +
            "  gl_FragColor = vec4(clamp(o, 0.0, 1.0), 1.0);\n" +
            "}\n";

    static final class Program extends BaseGlShaderProgram {
        final GlProgram gl;
        final float scale;
        final float strength;
        int inW = 1, inH = 1;

        Program(boolean useHdr, float scale, float strength) throws VideoFrameProcessingException {
            super(useHdr, 1);
            this.scale = scale;
            this.strength = strength;
            try {
                gl = new GlProgram(VERTEX, FRAGMENT);
            } catch (GlUtil.GlException e) {
                throw new VideoFrameProcessingException(e);
            }
            gl.setBufferAttribute("aFramePosition", GlUtil.getNormalizedCoordinateBounds(),
                    GlUtil.HOMOGENEOUS_COORDINATE_VECTOR_SIZE);
        }

        @Override
        public Size configure(int inputWidth, int inputHeight) {
            inW = Math.max(1, inputWidth);
            inH = Math.max(1, inputHeight);
            int w = Math.round(inW * scale / 2f) * 2, h = Math.round(inH * scale / 2f) * 2;
            return new Size(Math.max(2, w), Math.max(2, h));
        }

        @Override
        public void drawFrame(int inputTexId, long presentationTimeUs) throws VideoFrameProcessingException {
            try {
                gl.use();
                gl.setSamplerTexIdUniform("uTexSampler", inputTexId, 0);
                gl.setFloatsUniform("uTexel", new float[]{1f / inW, 1f / inH});
                gl.setFloatUniform("uSharp", strength);
                gl.bindAttributesAndUniforms();
                GLES20.glDrawArrays(GLES20.GL_TRIANGLE_STRIP, 0, 4);
            } catch (GlUtil.GlException e) {
                throw new VideoFrameProcessingException(e, presentationTimeUs);
            }
        }

        @Override
        public void release() throws VideoFrameProcessingException {
            super.release();
            try {
                gl.delete();
            } catch (GlUtil.GlException e) {
                throw new VideoFrameProcessingException(e);
            }
        }
    }
}
