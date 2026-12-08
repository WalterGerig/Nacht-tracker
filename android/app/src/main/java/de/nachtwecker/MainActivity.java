package de.nachtwecker;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.webkit.GeolocationPermissions;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceError;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.view.WindowInsets;
import android.widget.FrameLayout;

/** Rahmen um die Nachtwecker-Web-App (GitHub Pages). */
public class MainActivity extends Activity {

    static final String APP_URL = "https://waltergerig.github.io/Nacht-tracker/";
    static final int STANDORT_ANFRAGE = 1;

    private WebView web;
    private GeolocationPermissions.Callback standortCallback;
    private String standortOrigin;

    @Override
    protected void onCreate(Bundle zustand) {
        super.onCreate(zustand);

        FrameLayout rahmen = new FrameLayout(this);
        rahmen.setBackgroundColor(0xFF0B1020);
        web = new WebView(this);
        web.setBackgroundColor(0xFF0B1020);
        rahmen.addView(web);
        setContentView(rahmen);

        // Android 15+: Inhalt nicht unter Status- und Navigationsleiste zeichnen
        if (Build.VERSION.SDK_INT >= 30) {
            rahmen.setOnApplyWindowInsetsListener((v, insets) -> {
                Insets i = insets.getInsets(WindowInsets.Type.systemBars() | WindowInsets.Type.displayCutout());
                v.setPadding(i.left, i.top, i.right, i.bottom);
                return WindowInsets.CONSUMED;
            });
        }

        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);      // Token und Einstellungen (localStorage)
        s.setGeolocationEnabled(true);
        s.setCacheMode(WebSettings.LOAD_DEFAULT);

        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest req) {
                Uri uri = req.getUrl();
                if ("waltergerig.github.io".equalsIgnoreCase(uri.getHost())) return false;
                startActivity(new Intent(Intent.ACTION_VIEW, uri)); // fremde Links im Browser
                return true;
            }

            @Override
            public void onReceivedError(WebView view, WebResourceRequest req, WebResourceError err) {
                if (req.isForMainFrame()) {
                    view.loadDataWithBaseURL(null,
                        "<html><body style='background:#0b1020;color:#e6eaf5;font-family:sans-serif;padding:24px'>"
                        + "<h2>Keine Verbindung</h2><p>Die Nachtwecker-Seite ist gerade nicht erreichbar.</p>"
                        + "<p><a style='color:#7aa2ff' href='" + APP_URL + "'>Nochmal versuchen</a></p></body></html>",
                        "text/html", "utf-8", null);
                }
            }
        });

        web.setWebChromeClient(new WebChromeClient() {
            @Override
            public void onGeolocationPermissionsShowPrompt(String origin, GeolocationPermissions.Callback cb) {
                if (checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED) {
                    cb.invoke(origin, true, false);
                } else {
                    standortOrigin = origin;
                    standortCallback = cb;
                    requestPermissions(new String[] {
                        Manifest.permission.ACCESS_FINE_LOCATION,
                        Manifest.permission.ACCESS_COARSE_LOCATION }, STANDORT_ANFRAGE);
                }
            }
        });

        if (zustand != null) web.restoreState(zustand);
        else web.loadUrl(APP_URL);
    }

    @Override
    public void onRequestPermissionsResult(int code, String[] rechte, int[] ergebnisse) {
        if (code == STANDORT_ANFRAGE && standortCallback != null) {
            boolean ok = false;
            for (int e : ergebnisse) ok |= e == PackageManager.PERMISSION_GRANTED;
            standortCallback.invoke(standortOrigin, ok, false);
            standortCallback = null;
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle zustand) {
        super.onSaveInstanceState(zustand);
        web.saveState(zustand);
    }

    @Override
    public void onBackPressed() {
        if (web.canGoBack()) web.goBack();
        else super.onBackPressed();
    }
}
