package com.gesturemouse.mobile;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.graphics.Bitmap;
import android.graphics.ImageFormat;
import android.graphics.Matrix;
import android.hardware.camera2.*;
import android.media.Image;
import android.media.ImageReader;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.os.Looper;
import android.os.SystemClock;
import android.view.Surface;
import android.view.WindowManager;
import android.util.Size;
import com.google.mediapipe.framework.image.BitmapImageBuilder;
import com.google.mediapipe.framework.image.MPImage;
import com.google.mediapipe.tasks.core.BaseOptions;
import com.google.mediapipe.tasks.vision.core.RunningMode;
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarker;
import com.google.mediapipe.tasks.vision.handlandmarker.HandLandmarkerResult;
import java.nio.ByteBuffer;
import java.util.Collections;
import java.util.List;

public class TrackingService extends Service {
    public static volatile boolean running;
    public static volatile String status = "Camera stopped";
    private final Handler main = new Handler(Looper.getMainLooper());
    private HandlerThread thread;
    private Handler worker;
    private CameraDevice camera;
    private CameraCaptureSession session;
    private ImageReader reader;
    private HandLandmarker landmarker;
    private HandProcessor processor;
    private volatile boolean stopping;
    private int sensorOrientation;
    private long lastFrame;

    @Override public IBinder onBind(Intent i) { return null; }
    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent != null && "STOP".equals(intent.getAction())) { stopSelf(); return START_NOT_STICKY; }
        if (running) return START_NOT_STICKY;
        if (GestureAccessibility.instance == null) { stopSelf(); return START_NOT_STICKY; }
        try {
            startForeground(42, notification());
            running = true; status = "Starting camera";
            GestureAccessibility.instance.showControls();
            thread = new HandlerThread("GestureMouse camera"); thread.start();
            worker = new Handler(thread.getLooper());
            worker.post(() -> openCamera());
        } catch (RuntimeException e) {
            status = "Could not start camera"; stopSelf();
        }
        return START_NOT_STICKY;
    }
    private Notification notification() {
        String channel = "tracking";
        NotificationManager nm = getSystemService(NotificationManager.class);
        if (android.os.Build.VERSION.SDK_INT >= 26) {
            nm.createNotificationChannel(new NotificationChannel(channel, "Hand tracking", NotificationManager.IMPORTANCE_LOW));
        }
        PendingIntent open = PendingIntent.getActivity(this, 1, new Intent(this, MainActivity.class),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        PendingIntent stop = PendingIntent.getService(this, 2, new Intent(this, TrackingService.class).setAction("STOP"),
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
        return new Notification.Builder(this, channel).setSmallIcon(R.drawable.icon)
            .setContentTitle("GestureMouse tracking").setContentText("Camera is active. Tap Stop to end tracking.")
            .setContentIntent(open).setOngoing(true).addAction(new Notification.Action.Builder(
                null, "Stop", stop).build()).build();
    }
    private void fail(String text) {
        main.post(() -> { if (!stopping) { status = text; stopSelf(); } });
    }
    private void openCamera() {
        try {
            BaseOptions base = BaseOptions.builder().setModelAssetPath("hand_landmarker.task").build();
            HandLandmarker.HandLandmarkerOptions options = HandLandmarker.HandLandmarkerOptions.builder()
                .setBaseOptions(base).setRunningMode(RunningMode.VIDEO).setNumHands(1).build();
            landmarker = HandLandmarker.createFromOptions(this, options);
            processor = new HandProcessor(new HandProcessor.Output() {
                public void move(float x,float y) { main.post(() -> { if (running && GestureAccessibility.instance!=null) GestureAccessibility.instance.move(x,y); }); }
                public void tap(boolean lp) { main.post(() -> { if (running && GestureAccessibility.instance!=null) GestureAccessibility.instance.tap(lp); }); }
                public void drag(float x,float y,float a,float b) { main.post(() -> { if (running && GestureAccessibility.instance!=null) GestureAccessibility.instance.drag(x,y,a,b); }); }
                public void scroll(float d) { main.post(() -> { if (running && GestureAccessibility.instance!=null) GestureAccessibility.instance.scroll(d); }); }
                public void lost() { main.post(() -> { if (GestureAccessibility.instance!=null) GestureAccessibility.instance.lost(); }); }
            });
            CameraManager manager = getSystemService(CameraManager.class);
            String id = null;
            CameraCharacteristics characteristics = null;
            for (String candidate : manager.getCameraIdList()) {
                CameraCharacteristics c = manager.getCameraCharacteristics(candidate);
                if (Integer.valueOf(CameraCharacteristics.LENS_FACING_FRONT).equals(c.get(CameraCharacteristics.LENS_FACING))) {
                    id = candidate; characteristics = c; break;
                }
            }
            if (id == null) { fail("No front camera found"); return; }
            Integer orientation = characteristics.get(CameraCharacteristics.SENSOR_ORIENTATION);
            sensorOrientation = orientation == null ? 270 : orientation;
            Size[] sizes = characteristics.get(CameraCharacteristics.SCALER_STREAM_CONFIGURATION_MAP)
                .getOutputSizes(ImageFormat.YUV_420_888);
            Size best = sizes[0]; int score = Integer.MAX_VALUE;
            for (Size s : sizes) {
                int distance = Math.abs(s.getWidth()-640)+Math.abs(s.getHeight()-480);
                if (distance < score) { best=s; score=distance; }
            }
            reader = ImageReader.newInstance(best.getWidth(), best.getHeight(), ImageFormat.YUV_420_888, 3);
            reader.setOnImageAvailableListener(this::onImage, worker);
            manager.openCamera(id, new CameraDevice.StateCallback() {
                @Override public void onOpened(CameraDevice device) {
                    if (stopping) { device.close(); return; }
                    camera = device;
                    try {
                        CaptureRequest.Builder request = device.createCaptureRequest(CameraDevice.TEMPLATE_PREVIEW);
                        request.addTarget(reader.getSurface());
                        device.createCaptureSession(Collections.singletonList(reader.getSurface()),
                            new CameraCaptureSession.StateCallback() {
                                @Override public void onConfigured(CameraCaptureSession s) {
                                    if (stopping) { s.close(); return; }
                                    session=s;
                                    try { s.setRepeatingRequest(request.build(), null, worker); status="Tracking · show an open palm"; }
                                    catch (Exception e) { fail("Could not start camera preview"); }
                                }
                                @Override public void onConfigureFailed(CameraCaptureSession s) { fail("Camera configuration failed"); }
                            }, worker);
                    } catch (Exception e) { fail("Camera session failed"); }
                }
                @Override public void onDisconnected(CameraDevice d) { d.close(); fail("Camera disconnected"); }
                @Override public void onError(CameraDevice d, int error) { d.close(); fail("Camera error " + error); }
            }, worker);
        } catch (Exception | LinkageError e) { fail("Camera or hand model could not start"); }
    }
    private int rotation() {
        WindowManager wm = (WindowManager)getSystemService(WINDOW_SERVICE);
        int r = wm.getDefaultDisplay().getRotation();
        int degrees = r == Surface.ROTATION_90 ? 90 : r == Surface.ROTATION_180 ? 180 : r == Surface.ROTATION_270 ? 270 : 0;
        return (sensorOrientation + degrees) % 360;
    }
    private static int clamp(int v) { return Math.max(0, Math.min(255, v)); }
    private Bitmap bitmap(Image image) {
        int w=image.getWidth(), h=image.getHeight();
        Image.Plane[] planes=image.getPlanes();
        ByteBuffer y=planes[0].getBuffer(), u=planes[1].getBuffer(), v=planes[2].getBuffer();
        int yr=planes[0].getRowStride(), yp=planes[0].getPixelStride();
        int ur=planes[1].getRowStride(), up=planes[1].getPixelStride();
        int vr=planes[2].getRowStride(), vp=planes[2].getPixelStride();
        int y0=y.position(), u0=u.position(), v0=v.position();
        int[] pixels=new int[w*h];
        for (int row=0; row<h; row++) for (int col=0; col<w; col++) {
            int yy=(y.get(y0+row*yr+col*yp)&255)-16;
            int uu=(u.get(u0+(row/2)*ur+(col/2)*up)&255)-128;
            int vv=(v.get(v0+(row/2)*vr+(col/2)*vp)&255)-128;
            int c=Math.max(0,yy)*1192;
            int red=clamp((c+1634*vv)>>10), green=clamp((c-833*vv-400*uu)>>10), blue=clamp((c+2066*uu)>>10);
            pixels[row*w+col]=0xff000000 | red<<16 | green<<8 | blue;
        }
        Bitmap raw=Bitmap.createBitmap(pixels,w,h,Bitmap.Config.ARGB_8888);
        Matrix matrix=new Matrix(); matrix.postRotate(rotation()); matrix.postScale(-1,1);
        Bitmap transformed=Bitmap.createBitmap(raw,0,0,w,h,matrix,true);
        if (transformed!=raw) raw.recycle();
        return transformed;
    }
    private void onImage(ImageReader source) {
        Image image=null;
        try {
            image=source.acquireLatestImage();
            long now=SystemClock.uptimeMillis();
            if (image==null || stopping || now-lastFrame<100 || landmarker==null) return;
            lastFrame=now;
            Bitmap b=bitmap(image);
            MPImage mp=new BitmapImageBuilder(b).build();
            try {
                HandLandmarkerResult result=landmarker.detectForVideo(mp, now);
                if (result.landmarks().isEmpty()) processor.lost();
                else processor.update(result.landmarks().get(0), now);
            } finally { mp.close(); }
        } catch (RuntimeException e) {
            if (!stopping) fail("Hand tracking stopped");
        } finally { if (image!=null) image.close(); }
    }
    @Override public void onDestroy() {
        stopping=true; running=false;
        if (GestureAccessibility.instance!=null) GestureAccessibility.instance.hideControls();
        if (worker!=null) worker.post(() -> {
            if (session!=null) session.close();
            if (camera!=null) camera.close();
            if (reader!=null) reader.close();
            if (landmarker!=null) landmarker.close();
            if (thread!=null) thread.quitSafely();
        });
        stopForeground(STOP_FOREGROUND_REMOVE);
        super.onDestroy();
    }
}
