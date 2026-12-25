package com.gesturemouse.mobile;

import com.google.mediapipe.tasks.components.containers.NormalizedLandmark;
import java.util.List;

final class HandProcessor {
    interface Output {
        void move(float x, float y);
        void tap(boolean longPress);
        void drag(float x, float y, float endX, float endY);
        void scroll(float delta);
        void lost();
    }
    private final Output output;
    private float x, y, startX, startY, scrollY;
    private boolean filtered, pinch, fist, longSent, scrolling, armed;
    private long fistSince, twoSince, pinchSince;
    HandProcessor(Output output) { this.output = output; }
    private static float dist(NormalizedLandmark a, NormalizedLandmark b) {
        return (float)Math.hypot(a.x()-b.x(), a.y()-b.y());
    }
    private static float clamp(float n) { return Math.max(0, Math.min(1, n)); }
    void lost() {
        filtered = pinch = fist = longSent = scrolling = armed = false;
        fistSince = twoSince = pinchSince = 0; output.lost();
    }
    void update(List<NormalizedLandmark> p, long now) {
        if (p == null || p.size() < 21) { lost(); return; }
        float scale = Math.max(.025f, dist(p.get(0), p.get(9)));
        boolean pinched = dist(p.get(4), p.get(8))/scale < (pinch ? .42f : .30f);
        boolean[] ext = new boolean[4];
        int[] tips = {8,12,16,20};
        int count = 0;
        for (int i=0; i<4; i++) {
            int t=tips[i]; ext[i]=dist(p.get(t),p.get(0)) > 1.12f*dist(p.get(t-2),p.get(0));
            if (ext[i]) count++;
        }
        if (!armed) {
            if (count >= 3 && !pinched) armed = true;
            else { output.lost(); return; }
        }
        float tx=clamp((p.get(9).x()-.12f)/.76f), ty=clamp((p.get(9).y()-.12f)/.76f);
        if (!filtered) { x=tx; y=ty; filtered=true; }
        else {
            float speed=(float)Math.hypot(tx-x,ty-y);
            float alpha=Math.min(.85f,.30f+speed*1.4f);
            x+=alpha*(tx-x); y+=alpha*(ty-y);
        }
        output.move(x,y);
        if (pinched && !pinch) { pinchSince=now; startX=x; startY=y; }
        if (!pinched && pinch && now-pinchSince>=120) {
            if (Math.hypot(x-startX,y-startY)>.025) output.drag(startX,startY,x,y);
            else output.tap(false);
        }
        pinch=pinched;
        boolean closed=count==0 && !pinched;
        if (closed && fistSince==0) { fistSince=now; startX=x; startY=y; }
        if (closed && now-fistSince>=220) fist=true;
        if (!closed) {
            if (fist && !pinched) output.drag(startX,startY,x,y);
            fist=false; fistSince=0;
        }
        boolean two=ext[0]&&ext[1]&&!ext[2]&&!ext[3]&&!pinched;
        if (two) {
            if (twoSince==0) twoSince=now;
            if (!longSent && now-twoSince>=700) { output.tap(true); longSent=true; }
        } else { twoSince=0; longSent=false; }
        boolean scroll=ext[0]&&ext[1]&&ext[2]&&!ext[3]&&!pinched;
        float sy=(p.get(8).y()+p.get(12).y()+p.get(16).y())/3;
        if (scroll) {
            if (!scrolling) scrollY=sy;
            float delta=sy-scrollY;
            if (Math.abs(delta)>.055f) {
                output.scroll(Math.max(-.45f,Math.min(.45f,delta*2))); scrollY=sy;
            }
        }
        scrolling=scroll;
    }
}
