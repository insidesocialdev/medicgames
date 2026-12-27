package com.thealifbata.shell;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ApplicationInfo;
import android.content.pm.PackageInfo;
import android.graphics.Color;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.util.Log;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowInsets;
import android.view.WindowInsetsController;
import android.view.WindowManager;
import android.webkit.ConsoleMessage;
import android.webkit.RenderProcessGoneDetail;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.FrameLayout;
import android.window.OnBackInvokedDispatcher;

import java.io.ByteArrayInputStream;
import java.io.IOException;
import java.util.Collections;
import java.util.HashMap;
import java.util.Locale;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** One full-screen game. Every game file is read from inside the app; only co-op and scores use the network. */
public class MainActivity extends Activity {
    private static final String TAG = "TABTGame";
    private static final String HOST = "medicgames.thealifbata.com";
    private static final String START = "https://" + HOST + "/games/" + BuildConfig.SLUG + "/";

    private static final int MIN_ENGINE = 88; // January 2021

    private FrameLayout root;
    private WebView web;
    private AlertDialog dialog;
    private AudioFocusRequest focus;
    private long lastCrash;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        root = new FrameLayout(this);
        root.setBackgroundColor(Color.BLACK);
        setContentView(root);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 33)
            getOnBackInvokedDispatcher().registerOnBackInvokedCallback(OnBackInvokedDispatcher.PRIORITY_DEFAULT, this::askLeave);
        focus = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                .setAudioAttributes(new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_GAME).setContentType(AudioAttributes.CONTENT_TYPE_MUSIC).build())
                .setOnAudioFocusChangeListener(c -> { }).build();
        startGame();
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void startGame() {
        try {
            web = new WebView(this);
        } catch (RuntimeException e) { // WebView is missing, disabled or being updated
            Log.e(TAG, "no webview", e);
            askUpdate();
            return;
        }
        if (engine() < MIN_ENGINE) { // the games use features older engines lack; they would show a blank screen
            Log.w(TAG, "webview too old: " + engine());
            web.destroy();
            web = null;
            askUpdate();
            return;
        }
        WebView.setWebContentsDebuggingEnabled((getApplicationInfo().flags & ApplicationInfo.FLAG_DEBUGGABLE) != 0);
        web.setBackgroundColor(Color.BLACK);
        web.setOverScrollMode(View.OVER_SCROLL_NEVER);
        web.setVerticalScrollBarEnabled(false);
        web.setHorizontalScrollBarEnabled(false);
        web.setLongClickable(false);
        web.setOnLongClickListener(v -> true);
        web.setHapticFeedbackEnabled(false);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setGeolocationEnabled(false);
        s.setSupportZoom(false);
        s.setTextZoom(100); // large system fonts must not break the game buttons
        s.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setWebViewClient(new Client());
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onConsoleMessage(ConsoleMessage m) {
                if (m.messageLevel() == ConsoleMessage.MessageLevel.ERROR)
                    Log.e(TAG, "js: " + m.message() + " @" + m.sourceId() + ":" + m.lineNumber());
                return true;
            }
        });
        root.addView(web, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        web.requestFocus();
        web.loadUrl(START);
    }

    private int engine() { // Chrome version inside the WebView; unknown engines are allowed through
        Matcher m = Pattern.compile("Chrome/(\\d+)").matcher(String.valueOf(web.getSettings().getUserAgentString()));
        return m.find() ? Integer.parseInt(m.group(1)) : MIN_ENGINE;
    }

    private void askUpdate() {
        PackageInfo p = WebView.getCurrentWebViewPackage();
        String id = p != null ? p.packageName : "com.google.android.webview";
        show(new AlertDialog.Builder(this).setTitle(R.string.webview_title).setMessage(R.string.webview_text).setCancelable(false)
                .setPositiveButton(R.string.update, (d, w) -> {
                    try { startActivity(new Intent(Intent.ACTION_VIEW, Uri.parse("https://play.google.com/store/apps/details?id=" + id))); }
                    catch (RuntimeException e) { Log.w(TAG, "no store"); }
                    finish();
                }).setNegativeButton(R.string.close, (d, w) -> finish()));
    }

    private final class Client extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            String path = u.getPath();
            if (!HOST.equals(u.getHost()) || path == null) return blocked(); // games may only talk to our own server
            if (path.equals("/ws") || path.startsWith("/api/")) return null;
            if (path.endsWith("/")) path += "index.html";
            try {
                Map<String, String> h = new HashMap<>();
                h.put("Cache-Control", "no-store");
                h.put("Access-Control-Allow-Origin", "*");
                String type = mime(path);
                boolean text = type.startsWith("text/") || type.endsWith("json");
                return new WebResourceResponse(type, text ? "utf-8" : null, 200, "OK", h, getAssets().open("www" + path));
            } catch (IOException e) {
                if (!path.equals("/favicon.ico")) Log.w(TAG, "missing " + path);
                return blocked();
            }
        }

        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (HOST.equals(u.getHost()) && u.getPath() != null && u.getPath().startsWith("/games/" + BuildConfig.SLUG)) return false;
            if (r.isForMainFrame() && "https".equals(u.getScheme())) {
                try { startActivity(new Intent(Intent.ACTION_VIEW, u).addCategory(Intent.CATEGORY_BROWSABLE)); }
                catch (RuntimeException e) { Log.w(TAG, "no browser"); }
            }
            return true;
        }

        @Override public void onPageFinished(WebView v, String url) { Log.i(TAG, "loaded " + url); }

        /** The game's web process died (usually low memory). Restart it instead of letting Android kill the whole app. */
        @Override public boolean onRenderProcessGone(WebView v, RenderProcessGoneDetail d) {
            Log.e(TAG, "renderer gone, crash=" + d.didCrash());
            root.removeView(v);
            v.destroy();
            if (v != web) return true;
            web = null;
            long now = System.currentTimeMillis();
            boolean again = now - lastCrash < 60_000;
            lastCrash = now;
            if (isFinishing() || isDestroyed()) return true;
            if (!again) startGame();
            else show(new AlertDialog.Builder(MainActivity.this).setTitle(R.string.broken_title).setMessage(R.string.broken_text).setCancelable(false)
                    .setPositiveButton(R.string.retry, (x, w) -> startGame()).setNegativeButton(R.string.close, (x, w) -> finish()));
            return true;
        }
    }

    private static WebResourceResponse blocked() {
        return new WebResourceResponse("text/plain", "utf-8", 404, "Not Found", Collections.emptyMap(), new ByteArrayInputStream(new byte[0]));
    }

    private static String mime(String p) {
        switch (p.substring(p.lastIndexOf('.') + 1).toLowerCase(Locale.ROOT)) {
            case "html": return "text/html";
            case "js": return "text/javascript";
            case "css": return "text/css";
            case "json": case "webmanifest": return "application/json";
            case "webp": return "image/webp";
            case "png": return "image/png";
            case "jpg": return "image/jpeg";
            case "svg": return "image/svg+xml";
            case "mp3": return "audio/mpeg";
            case "woff2": return "font/woff2";
            default: return "application/octet-stream";
        }
    }

    private void show(AlertDialog.Builder b) {
        if (dialog != null) dialog.dismiss();
        if (isFinishing() || isDestroyed()) return;
        dialog = b.create();
        dialog.setOnDismissListener(d -> immersive());
        dialog.show();
    }

    private void askLeave() {
        show(new AlertDialog.Builder(this).setTitle(R.string.leave_title)
                .setPositiveButton(R.string.leave, (d, w) -> finish()).setNegativeButton(R.string.stay, null));
    }

    @SuppressWarnings("deprecation") @SuppressLint("GestureBackNavigation")
    @Override public void onBackPressed() { askLeave(); } // Android 12 and older

    @SuppressWarnings("deprecation")
    private void immersive() {
        if (Build.VERSION.SDK_INT >= 30) {
            getWindow().setDecorFitsSystemWindows(false);
            WindowInsetsController c = getWindow().getInsetsController();
            if (c != null) {
                c.setSystemBarsBehavior(WindowInsetsController.BEHAVIOR_SHOW_TRANSIENT_BARS_BY_SWIPE);
                c.hide(WindowInsets.Type.systemBars());
            }
        } else getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
                | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY | View.SYSTEM_UI_FLAG_LAYOUT_STABLE
                | View.SYSTEM_UI_FLAG_LAYOUT_FULLSCREEN | View.SYSTEM_UI_FLAG_LAYOUT_HIDE_NAVIGATION);
    }

    @Override public void onWindowFocusChanged(boolean has) { super.onWindowFocusChanged(has); if (has) immersive(); }

    @Override protected void onResume() {
        super.onResume();
        if (web != null) { web.onResume(); web.resumeTimers(); }
        ((AudioManager) getSystemService(Context.AUDIO_SERVICE)).requestAudioFocus(focus);
    }

    @Override protected void onPause() { // calls, other apps, screen off: stop drawing and sound, save battery
        if (web != null) { web.onPause(); web.pauseTimers(); }
        ((AudioManager) getSystemService(Context.AUDIO_SERVICE)).abandonAudioFocusRequest(focus);
        super.onPause();
    }

    @Override protected void onDestroy() {
        if (dialog != null) dialog.dismiss();
        if (web != null) { web.resumeTimers(); root.removeView(web); web.destroy(); web = null; }
        super.onDestroy();
    }
}
