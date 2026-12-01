"""Lipad Tracker: nasa iisang file ang Android app at website.
Patakbuhin: python lipad.py  (gagawa ng folder na android/ at web/)
"""
import base64
from pathlib import Path

TEXT = {}
BINARY = {}

TEXT['android/app/build.gradle'] = r'''plugins { id 'com.android.application' version '8.5.2' }
android {
    namespace 'ph.lipad.tracker'
    compileSdk 34
    defaultConfig { applicationId 'ph.lipad.tracker'; minSdk 26; targetSdk 34; versionCode 1; versionName '1.0' }
    compileOptions { sourceCompatibility JavaVersion.VERSION_17; targetCompatibility JavaVersion.VERSION_17 }
}
'''

TEXT['android/app/src/main/AndroidManifest.xml'] = r'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.INTERNET" />
    <uses-permission android:name="android.permission.ACCESS_COARSE_LOCATION" />
    <uses-permission android:name="android.permission.ACCESS_FINE_LOCATION" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_LOCATION" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.WAKE_LOCK" />
    <application android:label="Lipad Tracker" android:icon="@drawable/icon"
        android:theme="@android:style/Theme.Material.NoActionBar">
        <activity android:name=".MainActivity" android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
        <service android:name=".TrackerService" android:exported="false" android:foregroundServiceType="location" />
    </application>
</manifest>
'''

TEXT['android/app/src/main/java/ph/lipad/tracker/MainActivity.java'] = r'''package ph.lipad.tracker;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.provider.Settings;
import android.view.View;
import android.widget.ArrayAdapter;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.Spinner;
import android.widget.TextView;
import java.util.ArrayList;

public class MainActivity extends Activity {
    private static final int[] RADII = {10, 25, 50, 100};
    private final Handler handler = new Handler(Looper.getMainLooper());
    private SharedPreferences prefs;
    private TextView status, log;
    private Spinner radius;

    private final Runnable refresh = new Runnable() {
        @Override public void run() {
            status.setText(prefs.getString("status", "Hindi pa nagbabantay."));
            log.setText(prefs.getString("log", "Wala pang naitatala."));
            handler.postDelayed(this, 3000);
        }
    };

    @Override protected void onCreate(Bundle saved) {
        super.onCreate(saved);
        prefs = getSharedPreferences("lipad", MODE_PRIVATE);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        int pad = (int) (20 * getResources().getDisplayMetrics().density);
        box.setPadding(pad, pad * 2, pad, pad);

        add(box, text("✈️ Lipad Tracker", 26));
        status = text("", 15);
        add(box, status);
        add(box, text("Layo ng babantayan", 13));
        radius = new Spinner(this);
        String[] names = new String[RADII.length];
        for (int i = 0; i < RADII.length; i++) names[i] = RADII[i] + " km";
        radius.setAdapter(new ArrayAdapter<>(this, android.R.layout.simple_spinner_dropdown_item, names));
        radius.setSelection(prefs.getInt("radiusIndex", 1));
        add(box, radius);
        add(box, button("▶ Simulan ang pagbabantay", v -> begin()));
        add(box, button("■ Itigil", v -> {
            stopService(new Intent(this, TrackerService.class));
            prefs.edit().putString("status", "Nakatigil.").apply();
        }));
        add(box, button("🔋 Battery settings (itakda ang app na Unrestricted)", v ->
            startActivity(new Intent(Settings.ACTION_APPLICATION_DETAILS_SETTINGS,
                android.net.Uri.parse("package:" + getPackageName())))));
        add(box, text("\nMga dumaan", 18));
        log = text("", 14);
        add(box, log);

        ScrollView scroll = new ScrollView(this);
        scroll.addView(box);
        setContentView(scroll);
    }

    private void add(LinearLayout box, View v) { box.addView(v); }

    private TextView text(String s, int size) {
        TextView t = new TextView(this);
        t.setText(s);
        t.setTextSize(size);
        t.setPadding(0, 8, 0, 8);
        return t;
    }

    private Button button(String s, View.OnClickListener click) {
        Button b = new Button(this);
        b.setText(s);
        b.setAllCaps(false);
        b.setOnClickListener(click);
        return b;
    }

    private boolean hasLocation() {
        return checkSelfPermission(Manifest.permission.ACCESS_FINE_LOCATION) == PackageManager.PERMISSION_GRANTED
            || checkSelfPermission(Manifest.permission.ACCESS_COARSE_LOCATION) == PackageManager.PERMISSION_GRANTED;
    }

    private void begin() {
        ArrayList<String> need = new ArrayList<>();
        if (!hasLocation()) {
            need.add(Manifest.permission.ACCESS_FINE_LOCATION);
            need.add(Manifest.permission.ACCESS_COARSE_LOCATION);
        }
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            need.add(Manifest.permission.POST_NOTIFICATIONS);
        }
        if (need.isEmpty()) startTracking();
        else requestPermissions(need.toArray(new String[0]), 1);
    }

    @Override public void onRequestPermissionsResult(int code, String[] permissions, int[] results) {
        if (hasLocation()) startTracking();
        else status.setText("Kailangan ang location permission.");
    }

    private void startTracking() {
        int i = radius.getSelectedItemPosition();
        prefs.edit().putInt("radiusIndex", i).putInt("radius", RADII[i])
            .putString("status", "Nagsisimula…").apply();
        startForegroundService(new Intent(this, TrackerService.class));
    }

    @Override protected void onResume() { super.onResume(); handler.post(refresh); }
    @Override protected void onPause() { super.onPause(); handler.removeCallbacks(refresh); }
}
'''

TEXT['android/app/src/main/java/ph/lipad/tracker/TrackerService.java'] = r'''package ph.lipad.tracker;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.SharedPreferences;
import android.content.pm.ServiceInfo;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.location.Location;
import android.location.LocationListener;
import android.location.LocationManager;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.IBinder;
import android.os.Looper;
import android.os.PowerManager;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.text.SimpleDateFormat;
import java.util.ArrayList;
import java.util.Date;
import java.util.HashMap;
import java.util.List;
import java.util.Locale;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;
import org.json.JSONArray;
import org.json.JSONObject;

public class TrackerService extends Service implements LocationListener {
    private static final String[] SOURCES = {
        "https://api.airplanes.live/v2/point/%s/%s/%d",
        "https://api.adsb.lol/v2/point/%s/%s/%d",
        "https://opendata.adsb.fi/api/v2/lat/%s/lon/%s/dist/%d"
    };
    private final HashMap<String, Long> seen = new HashMap<>();
    private ScheduledExecutorService worker;
    private PowerManager.WakeLock wake;
    private volatile Location here;
    private SharedPreferences prefs;
    private NotificationManager notices;

    @Override public IBinder onBind(Intent intent) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int startId) {
        prefs = getSharedPreferences("lipad", MODE_PRIVATE);
        notices = getSystemService(NotificationManager.class);
        notices.createNotificationChannel(new NotificationChannel("watch", "Nagbabantay", NotificationManager.IMPORTANCE_LOW));
        NotificationChannel planes = new NotificationChannel("planes", "Dumaang eroplano", NotificationManager.IMPORTANCE_HIGH);
        planes.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        notices.createNotificationChannel(planes);
        try {
            if (Build.VERSION.SDK_INT >= 29) startForeground(1, ongoing("Hinahanap ang lokasyon…"), ServiceInfo.FOREGROUND_SERVICE_TYPE_LOCATION);
            else startForeground(1, ongoing("Hinahanap ang lokasyon…"));
            if (worker != null) return START_STICKY;
            LocationManager lm = getSystemService(LocationManager.class);
            for (String provider : new String[]{LocationManager.NETWORK_PROVIDER, LocationManager.GPS_PROVIDER}) {
                try {
                    Location last = lm.getLastKnownLocation(provider);
                    if (last != null && (here == null || last.getTime() > here.getTime())) here = last;
                    lm.requestLocationUpdates(provider, 60000, 100, this, Looper.getMainLooper());
                } catch (IllegalArgumentException | SecurityException ignored) { }
            }
        } catch (RuntimeException e) {
            status("Hindi masimulan. Buksan ang app at pindutin ulit ang Simulan.");
            stopSelf();
            return START_NOT_STICKY;
        }
        wake = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "lipad:watch");
        wake.acquire();
        worker = Executors.newSingleThreadScheduledExecutor();
        worker.scheduleWithFixedDelay(this::check, 0, 15, TimeUnit.SECONDS);
        return START_STICKY;
    }

    @Override public void onDestroy() {
        if (worker != null) worker.shutdownNow();
        if (wake != null && wake.isHeld()) wake.release();
        getSystemService(LocationManager.class).removeUpdates(this);
        super.onDestroy();
    }

    @Override public void onLocationChanged(Location l) { here = l; }
    @Override public void onProviderEnabled(String p) { }
    @Override public void onProviderDisabled(String p) { }
    @Override public void onStatusChanged(String p, int s, Bundle b) { }

    private Notification ongoing(String text) {
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        return new Notification.Builder(this, "watch").setSmallIcon(android.R.drawable.ic_menu_compass)
            .setContentTitle("Lipad Tracker").setContentText(text).setContentIntent(open)
            .setOngoing(true).setOnlyAlertOnce(true).build();
    }

    private void status(String text) {
        prefs.edit().putString("status", text).apply();
    }

    private void report(String text) {
        if (worker == null || worker.isShutdown()) return;
        status(text);
        notices.notify(1, ongoing(text));
    }

    private static byte[] download(String address) throws IOException {
        HttpURLConnection c = (HttpURLConnection) new URL(address).openConnection();
        c.setConnectTimeout(8000);
        c.setReadTimeout(8000);
        c.setRequestProperty("User-Agent", "LipadTracker/1.0 (personal Android app)");
        try (InputStream in = c.getInputStream()) {
            ByteArrayOutputStream out = new ByteArrayOutputStream();
            byte[] buffer = new byte[8192];
            for (int n; (n = in.read(buffer)) > 0; ) out.write(buffer, 0, n);
            return out.toByteArray();
        } finally {
            c.disconnect();
        }
    }

    private static JSONObject json(String address) throws Exception {
        return new JSONObject(new String(download(address), "UTF-8"));
    }

    private void check() {
        try {
            Location at = here;
            if (at == null) { report("Wala pang lokasyon. Buksan ang Location ng phone."); return; }
            int km = prefs.getInt("radius", 25);
            JSONArray list = null;
            for (String source : SOURCES) {
                try {
                    JSONObject j = json(String.format(Locale.US, source, String.valueOf(at.getLatitude()),
                        String.valueOf(at.getLongitude()), (int) Math.ceil(km / 1.852)));
                    list = j.optJSONArray("ac");
                    if (list == null) list = j.optJSONArray("aircraft");
                    if (list != null) break;
                } catch (Exception ignored) { }
            }
            if (list == null) { report("Walang makuhang data. Susubok ulit…"); return; }

            List<Object[]> near = new ArrayList<>();
            for (int i = 0; i < list.length(); i++) {
                JSONObject p = list.getJSONObject(i);
                if (!p.has("lat") || !p.has("lon") || "ground".equals(p.optString("alt_baro"))) continue;
                float[] d = new float[1];
                Location.distanceBetween(at.getLatitude(), at.getLongitude(), p.getDouble("lat"), p.getDouble("lon"), d);
                if (d[0] <= km * 1000f) near.add(new Object[]{d[0] / 1000f, p});
            }
            near.sort((a, b) -> Float.compare((Float) a[0], (Float) b[0]));
            report("Nagbabantay · " + near.size() + " eroplano sa loob ng " + km + " km · " + time("h:mm a"));

            int sent = 0;
            long now = System.currentTimeMillis();
            for (Object[] item : near) {
                JSONObject p = (JSONObject) item[1];
                String hex = p.optString("hex");
                Long before = seen.get(hex);
                if (before != null && now - before < 1800000) { seen.put(hex, now); continue; }
                if (sent == 3) break;
                seen.put(hex, now);
                announce(p, hex, (Float) item[0]);
                sent++;
            }
        } catch (Throwable e) {
            report("May error, susubok ulit…");
        }
    }

    private static String time(String pattern) {
        return new SimpleDateFormat(pattern, Locale.US).format(new Date());
    }

    private void announce(JSONObject p, String hex, float km) {
        String reg = p.optString("r", "—");
        String call = p.optString("flight").trim();
        if (call.isEmpty()) call = reg.equals("—") ? hex : reg;
        String model = p.optString("desc", p.optString("t", "Di alam ang model"));
        String alt = p.opt("alt_baro") instanceof Number ? Math.round(p.optDouble("alt_baro") * 0.3048) + " m" : "—";
        String speed = p.has("gs") ? Math.round(p.optDouble("gs") * 1.852) + " km/h" : "—";
        String distance = String.format(Locale.US, "%.1f km", km);
        String title = "✈️ " + call + " · " + distance;
        String details = model + "\nRegistration: " + reg + "\nTaas: " + alt + " · Bilis: " + speed;

        String line = time("MMM d, h:mm a") + "\n" + call + " · " + reg + " · " + distance + "\n" + model;
        String old = prefs.getString("log", "");
        String all = old.isEmpty() ? line : line + "\n\n" + old;
        if (all.length() > 8000) all = all.substring(0, 8000);
        prefs.edit().putString("log", all).apply();

        Notification.Builder b = new Notification.Builder(this, "planes")
            .setSmallIcon(android.R.drawable.ic_menu_compass).setContentTitle(title)
            .setContentText(model + " · " + reg).setVisibility(Notification.VISIBILITY_PUBLIC)
            .setAutoCancel(true).setStyle(new Notification.BigTextStyle().bigText(details));
        Intent tap = new Intent(this, MainActivity.class);
        // Planespotters: litrato sa memory lang, may credit at link
        try {
            JSONObject photo = json("https://api.planespotters.net/pub/photos/hex/" + Uri.encode(hex))
                .getJSONArray("photos").getJSONObject(0);
            byte[] bytes = download(photo.getJSONObject("thumbnail_large").getString("src"));
            Bitmap picture = BitmapFactory.decodeByteArray(bytes, 0, bytes.length);
            if (picture != null) {
                String credit = "📷 " + photo.getString("photographer") + " / Planespotters.net";
                b.setLargeIcon(picture).setStyle(new Notification.BigPictureStyle().bigPicture(picture)
                    .setSummaryText(reg + " · " + alt + " · " + credit));
                tap = new Intent(Intent.ACTION_VIEW, Uri.parse(photo.getString("link")));
            }
        } catch (Exception ignored) { }
        b.setContentIntent(PendingIntent.getActivity(this, hex.hashCode(), tap,
            PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
        if (!worker.isShutdown()) notices.notify(hex, 2, b.build());
    }
}
'''

BINARY['android/app/src/main/res/drawable/icon.png'] = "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"

TEXT['android/settings.gradle'] = r'''pluginManagement { repositories { google(); mavenCentral(); gradlePluginPortal() } }
dependencyResolutionManagement { repositories { google(); mavenCentral() } }
rootProject.name = 'LipadTracker'
include ':app'
'''

BINARY['web/icon-192.png'] = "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"

BINARY['web/icon-512.png'] = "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"

TEXT['web/index.html'] = r'''<!doctype html>
<html lang="tl">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="icon-192.png">
<meta name="theme-color" content="#0d1220">
<title>Lipad Tracker</title>
<style>
*{box-sizing:border-box}
body{margin:0;font-family:system-ui,sans-serif;background:radial-gradient(circle at 50% 0,#1d2b52,#090d18 60%) fixed #090d18;color:#eef2ff;padding:16px;max-width:520px;margin-inline:auto}
h1{font-size:22px;margin:0 0 4px}h2{font-size:16px;margin:24px 0 8px}
button,select,input{font:inherit;padding:11px;border-radius:12px;border:1px solid #34405e;background:#161e33;color:inherit}
button{background:#2f6bff;border:0;font-weight:600}
.row{display:flex;gap:8px;margin-bottom:8px}.row>*{flex:1;min-width:0}
summary{color:#9aa8c7;font-size:14px;padding:6px 0}
#status{color:#9aa8c7;font-size:14px;margin:8px 0 12px}
#radar{display:block;width:min(100%,300px);margin:0 auto 16px}
.card{background:#141a2bdd;border:1px solid #ffffff1f;border-radius:24px;padding:16px;margin-bottom:14px;box-shadow:0 10px 30px #0006}
.head{display:flex;gap:12px;justify-content:space-between}
.info{min-width:0}.live{color:#3ee07a;font-size:12px;font-weight:700}
.call{font-size:30px;font-weight:800;letter-spacing:.5px}
.sub{color:#9aa8c7;font-size:14px}.route{font-weight:600;font-size:14px;margin-top:4px}
.photo{width:46%;flex:none}.photo img{width:100%;display:block;border-radius:14px}
.photo div{font-size:10px;color:#9aa8c7;padding-top:4px}.photo a{color:#9aa8c7}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:14px 8px;border-top:1px solid #ffffff1a;margin-top:12px;padding-top:12px}
.grid b{display:block;font-size:17px;white-space:nowrap}.grid span{font-size:10px;color:#9aa8c7}
#log div{display:flex;justify-content:space-between;gap:8px;padding:10px 2px;border-bottom:1px solid #ffffff14;font-size:14px}
#log span{color:#9aa8c7;text-align:right}
</style>
</head>
<body>
<h1>✈️ Lipad Tracker</h1>
<div id="status">Pindutin ang GPS para makita ang nalipad sa inyo.</div>
<div class="row">
  <button id="gps">📍 Gamitin ang GPS</button>
  <select id="radius" aria-label="Layo ng hahanapin">
    <option value="25">25 km</option><option value="50" selected>50 km</option>
    <option value="100">100 km</option><option value="250">250 km</option>
  </select>
</div>
<details><summary>Manual na lokasyon</summary>
<div class="row">
  <input id="lat" inputmode="decimal" placeholder="Latitude" value="14.5995">
  <input id="lon" inputmode="decimal" placeholder="Longitude" value="120.9842">
  <button id="go">Hanapin</button>
</div></details>
<svg id="radar" viewBox="-110 -110 220 220" role="img" aria-label="Radar: ikaw ang gitna, Hilaga ang itaas"></svg>
<div id="list"></div>
<h2>Mga dumaan</h2>
<div class="sub">Naitatala lang habang bukas ang website.</div>
<div id="log"></div>
<script>
const $ = id => document.getElementById(id);
const SOURCES = [
  (a,o,n) => `https://api.airplanes.live/v2/point/${a}/${o}/${n}`,
  (a,o,n) => `https://api.adsb.lol/v2/point/${a}/${o}/${n}`,
  (a,o,n) => `https://opendata.adsb.fi/api/v2/lat/${a}/lon/${o}/dist/${n}`
];
const cards = new Map(), photos = new Map();
let timer, run = 0;

const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const rad = d => d * Math.PI / 180;
function km(a, b, c, d) {
  const h = Math.sin(rad(c-a)/2)**2 + Math.cos(rad(a))*Math.cos(rad(c))*Math.sin(rad(d-b)/2)**2;
  return 12742 * Math.asin(Math.sqrt(h));
}
function direction(a, b, c, d) {
  const y = Math.sin(rad(d-b))*Math.cos(rad(c));
  const x = Math.cos(rad(a))*Math.sin(rad(c)) - Math.sin(rad(a))*Math.cos(rad(c))*Math.cos(rad(d-b));
  const deg = (Math.atan2(y, x)*180/Math.PI + 360) % 360;
  return ['Hilaga','Hilagang-silangan','Silangan','Timog-silangan','Timog','Timog-kanluran','Kanluran','Hilagang-kanluran'][Math.round(deg/45) % 8];
}

async function getJson(url) {
  const c = new AbortController(), t = setTimeout(() => c.abort(), 8000);
  try {
    const r = await fetch(url, {signal: c.signal});
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } finally { clearTimeout(t); }
}

// Planespotters: direktang load sa browser, may credit at link sa photographer
function photoFor(hex) {
  const old = photos.get(hex);
  if (old && Date.now() - old.at < 36e5) return old.p;
  const p = getJson(`https://api.planespotters.net/pub/photos/hex/${encodeURIComponent(hex)}`)
    .then(j => j.photos?.[0] || null)
    .catch(() => { photos.delete(hex); return undefined; });
  photos.set(hex, {at: Date.now(), p});
  return p;
}
async function showPhoto(hex, el) {
  const p = await photoFor(hex);
  if (!p) { el.innerHTML = `<div>${p === null ? 'Walang litrato ng eroplanong ito' : 'Hindi ma-load ang litrato'}</div>`; return; }
  const src = p.thumbnail_large?.src || p.thumbnail?.src;
  el.innerHTML = `<a href="${esc(p.link)}" target="_blank" rel="noopener"><img src="${esc(src)}" alt="Litrato ng eroplano"></a><div>📷 ${esc(p.photographer)} · <a href="${esc(p.link)}" target="_blank" rel="noopener">Planespotters.net</a></div>`;
}

// Airline at ruta ayon sa callsign (adsbdb), maaaring wala o luma
async function showRoute(call, el) {
  if (!call) return;
  try {
    const f = (await getJson(`https://api.adsbdb.com/v0/callsign/${encodeURIComponent(call)}`)).response.flightroute;
    el.airline = f.airline?.name || '';
    el.route = `${f.origin.iata_code} → ${f.destination.iata_code}`;
    const info = el.querySelector('.info');
    info.children[2].textContent = el.airline;
    info.children[4].textContent = el.route;
  } catch (e) {}
}

function radar(near, la, lo, max) {
  let h = [100, 66, 33].map(r => `<circle r="${r}" fill="none" stroke="#3b5185"/>`).join('') +
    '<path d="M-100 0H100M0-100V100" stroke="#25345a"/><circle r="4" fill="#3ee07a"/><text y="-102" fill="#9aa8c7" font-size="9" text-anchor="middle">H</text>';
  for (const p of near) {
    const x = (p.lon - lo) * 111.32 * Math.cos(rad(la)) / max * 100, y = -(p.lat - la) * 110.57 / max * 100;
    h += `<g transform="translate(${x} ${y})"><path d="M0-7 5 6 0 3-5 6Z" fill="#ffc857" transform="rotate(${+p.track || 0})"/><text y="15" fill="#eef2ff" font-size="7" text-anchor="middle">${esc(p.flight?.trim() || p.r || '')}</text></g>`;
  }
  $('radar').innerHTML = h;
}

// Kasaysayan sa phone mismo; isang tala kada eroplano kada oras
let log = [];
try { log = JSON.parse(localStorage.getItem('lipadLog')) || []; } catch (e) {}
function remember(near) {
  const now = Date.now();
  for (const p of near) {
    if (log.some(x => x.hex === p.hex && now - x.at < 36e5)) continue;
    log.unshift({hex: p.hex, at: now, name: p.flight?.trim() || p.r || p.hex, info: [p.r, p.t, p.d.toFixed(1) + ' km'].filter(Boolean).join(' · ')});
  }
  log = log.slice(0, 50);
  try { localStorage.setItem('lipadLog', JSON.stringify(log)); } catch (e) {}
  showLog();
}
function showLog() {
  $('log').innerHTML = log.map(x => `<div><b>${esc(x.name)}</b><span>${esc(x.info)}<br>${esc(new Date(x.at).toLocaleString('en-PH', {month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit'}))}</span></div>`).join('');
}

async function load() {
  clearTimeout(timer);
  const mine = ++run;
  const la = parseFloat($('lat').value), lo = parseFloat($('lon').value), max = +$('radius').value;
  if (!(Math.abs(la) <= 90 && Math.abs(lo) <= 180)) { $('status').textContent = 'Maling latitude o longitude.'; return; }
  let data;
  for (const s of SOURCES) {
    try {
      const j = await getJson(s(la, lo, Math.ceil(max / 1.852)));
      data = j.ac || j.aircraft;
      if (data) break;
    } catch (e) {}
  }
  if (mine !== run) return;
  if (!data) {
    $('status').textContent = 'Hindi makakuha ng flight data. Luma ang nakikita kung meron. Susubok ulit…';
  } else {
    const near = data.filter(p => p.lat != null && p.lon != null && p.alt_baro !== 'ground')
      .map(p => ({...p, d: km(la, lo, p.lat, p.lon)}))
      .filter(p => p.d <= max).sort((a, b) => a.d - b.d).slice(0, 10);
    radar(near, la, lo, max);
    remember(near);
    const keep = new Set(near.map(p => p.hex));
    for (const [hex, el] of cards) if (!keep.has(hex)) { el.remove(); cards.delete(hex); }
    near.forEach((p, i) => {
      let el = cards.get(p.hex);
      if (!el) {
        el = document.createElement('div');
        el.className = 'card';
        el.innerHTML = '<div class="head"><div class="info"></div><div class="photo"><div>Naglo-load ng litrato…</div></div></div><div class="body"></div>';
        cards.set(p.hex, el);
        // pagitan para hindi ma-rate limit
        const box = el;
        setTimeout(() => { showPhoto(p.hex, box.querySelector('.photo')); showRoute(p.flight?.trim(), box); }, i * 300);
      }
      const alt = typeof p.alt_baro === 'number' ? Math.round(p.alt_baro * 0.3048).toLocaleString() + ' m' : '—';
      const spd = p.gs != null ? Math.round(p.gs * 1.852) + ' km/h' : '—';
      el.querySelector('.info').innerHTML = `<div class="live">● Live</div>
        <div class="call">${esc(p.flight?.trim() || p.r || 'Walang callsign')}</div>
        <div class="sub">${esc(el.airline || '')}</div>
        <div class="sub">${esc(p.desc || p.t || 'Di alam ang model')}</div>
        <div class="route">${esc(el.route || '')}</div>`;
      el.querySelector('.body').innerHTML = `<div class="grid">
          <div><b>${alt}</b><span>TAAS</span></div>
          <div><b>${spd}</b><span>BILIS</span></div>
          <div><b>${p.d.toFixed(1)} km</b><span>LAYO</span></div>
          <div><b>${esc(p.r || '—')}</b><span>REGISTRATION</span></div>
          <div><b>${esc(p.t || '—')}</b><span>TYPE</span></div>
          <div><b>${direction(la, lo, p.lat, p.lon)}</b><span>TUMINGIN SA</span></div>
        </div>`;
      $('list').appendChild(el);
    });
    $('status').textContent = near.length
      ? `${near.length} pinakamalapit na eroplano · ${new Date().toLocaleTimeString()}`
      : 'Walang nakikitang eroplano sa lugar ngayon. Subukan ang mas malaking radius.';
  }
  timer = setTimeout(load, 10000);
}

radar([], 0, 0, 1);
showLog();
$('go').onclick = load;
$('radius').onchange = load;
$('gps').onclick = () => {
  const fail = () => $('status').textContent = 'Hindi makuha ang GPS. I-type ang latitude at longitude (makikita sa Google Maps).';
  if (!navigator.geolocation) return fail();
  $('status').textContent = 'Kinukuha ang lokasyon…';
  navigator.geolocation.getCurrentPosition(p => {
    $('lat').value = p.coords.latitude.toFixed(4);
    $('lon').value = p.coords.longitude.toFixed(4);
    load();
  }, fail, {enableHighAccuracy: true, timeout: 15000});
};

if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js');
</script>
</body>
</html>
'''

TEXT['web/manifest.webmanifest'] = r'''{
 "name": "Lipad Tracker",
 "short_name": "Lipad",
 "start_url": "./",
 "scope": "./",
 "display": "standalone",
 "background_color": "#0d1220",
 "theme_color": "#0d1220",
 "icons": [
  {
   "src": "icon-192.png",
   "sizes": "192x192",
   "type": "image/png",
   "purpose": "any maskable"
  },
  {
   "src": "icon-512.png",
   "sizes": "512x512",
   "type": "image/png",
   "purpose": "any maskable"
  }
 ]
}'''

TEXT['web/sw.js'] = r'''// App files lang ang naka-cache; laging live ang flight data at litrato
const C = 'lipad-v1';
self.addEventListener('install', e => e.waitUntil(caches.open(C).then(c => c.addAll(['./', 'index.html', 'manifest.webmanifest', 'icon-192.png', 'icon-512.png']))));
self.addEventListener('fetch', e => {
  if (new URL(e.request.url).origin !== location.origin) return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
'''


def main():
    items = [(n, t.encode("utf-8")) for n, t in TEXT.items()]
    items += [(n, base64.b64decode(b)) for n, b in BINARY.items()]
    for name, data in items:
        path = Path(name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"Nagawa ang {len(items)} files.")


if __name__ == "__main__":
    main()
