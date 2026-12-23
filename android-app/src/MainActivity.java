package com.kartproduction.kackup;

import android.app.*;
import android.content.*;
import android.content.pm.*;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.provider.DocumentsContract;
import android.provider.DocumentsContract.Document;
import android.view.View;
import android.widget.*;
import org.json.*;
import java.io.*;
import java.security.MessageDigest;
import java.text.SimpleDateFormat;
import java.util.*;

public class MainActivity extends Activity {
    private static final int BACKUP = 1, RESTORE = 2;
    private final String token = UUID.randomUUID().toString();
    private final ArrayDeque<JSONObject> queue = new ArrayDeque<JSONObject>();
    private TextView log;
    private Button backup, restore;
    private Uri tree;
    private final Set<String> chosen = new HashSet<String>();
    private String root, current;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        LinearLayout box = new LinearLayout(this);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(32, 32, 32, 32);
        backup = button(box, "Back up apps / ब्याकअप", BACKUP);
        restore = button(box, "Restore missing apps / रिस्टोर", RESTORE);
        log = new TextView(this);
        log.setText("Only APK files are saved. App data, logins and chats are NOT backed up.\n"
                + "एपको डाटा, लगइन र च्याट ब्याकअप हुँदैन।\n\n"
                + "Choose a folder on an SD card or USB drive, or copy it to a computer before wiping.\n");
        ScrollView scroll = new ScrollView(this);
        scroll.addView(log);
        box.addView(scroll);
        setContentView(box);
    }

    private Button button(LinearLayout box, String label, final int code) {
        Button b = new Button(this);
        b.setText(label);
        b.setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                if (code == BACKUP) pickApps();
                else startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), code);
            }
        });
        box.addView(b);
        return b;
    }

    /** Checklist of downloaded apps; the folder is chosen afterwards. */
    private void pickApps() {
        final PackageManager pm = getPackageManager();
        Map<String, String> sorted = new TreeMap<String, String>(String.CASE_INSENSITIVE_ORDER);
        for (ApplicationInfo info : pm.getInstalledApplications(0)) {
            if ((info.flags & ApplicationInfo.FLAG_SYSTEM) != 0 || info.packageName.equals(getPackageName())) continue;
            sorted.put(pm.getApplicationLabel(info) + "\n" + info.packageName, info.packageName);
        }
        if (sorted.isEmpty()) {
            say("No downloaded apps found.");
            return;
        }
        final String[] labels = sorted.keySet().toArray(new String[0]);
        final String[] packages = sorted.values().toArray(new String[0]);
        final boolean[] ticked = new boolean[labels.length];
        Arrays.fill(ticked, true);
        final AlertDialog dialog = new AlertDialog.Builder(this)
                .setTitle("Choose apps / एप छान्नुहोस्")
                .setMultiChoiceItems(labels, ticked, new DialogInterface.OnMultiChoiceClickListener() {
                    public void onClick(DialogInterface d, int which, boolean on) { ticked[which] = on; }
                })
                .setPositiveButton("Back up", new DialogInterface.OnClickListener() {
                    public void onClick(DialogInterface d, int w) {
                        chosen.clear();
                        for (int i = 0; i < ticked.length; i++) if (ticked[i]) chosen.add(packages[i]);
                        if (chosen.isEmpty()) say("No apps selected.");
                        else startActivityForResult(new Intent(Intent.ACTION_OPEN_DOCUMENT_TREE), BACKUP);
                    }
                })
                .setNegativeButton("Cancel", null)
                .setNeutralButton("All / None", null)
                .show();
        // Set after show() so that this button does not close the dialog.
        dialog.getButton(AlertDialog.BUTTON_NEUTRAL).setOnClickListener(new View.OnClickListener() {
            public void onClick(View v) {
                boolean on = false;
                for (boolean t : ticked) if (!t) on = true;
                for (int i = 0; i < ticked.length; i++) {
                    ticked[i] = on;
                    dialog.getListView().setItemChecked(i, on);
                }
            }
        });
    }

    private void say(final String text) {
        runOnUiThread(new Runnable() {
            public void run() { log.append(text + "\n"); }
        });
    }

    private void busy(final boolean on) {
        runOnUiThread(new Runnable() {
            public void run() {
                backup.setEnabled(!on);
                restore.setEnabled(!on);
                if (on) getWindow().addFlags(128); else getWindow().clearFlags(128); // keep screen on
            }
        });
    }

    @Override
    protected void onActivityResult(final int code, int result, Intent data) {
        if (result != RESULT_OK || data == null || data.getData() == null) return;
        tree = data.getData();
        root = DocumentsContract.getTreeDocumentId(tree);
        busy(true);
        new Thread(new Runnable() {
            public void run() {
                try {
                    if (code == BACKUP) backUp(); else load();
                } catch (Exception e) {
                    say("ERROR: " + e.getMessage());
                    busy(false);
                }
            }
        }).start();
    }

    private Uri uri(String id) {
        return DocumentsContract.buildDocumentUriUsingTree(tree, id);
    }

    private String create(String parent, String name, String type) throws Exception {
        Uri made = DocumentsContract.createDocument(getContentResolver(), uri(parent), type, name);
        if (made == null) throw new IOException("Cannot create " + name);
        return DocumentsContract.getDocumentId(made);
    }

    private Map<String, String> children(String id) {
        Map<String, String> found = new TreeMap<String, String>(Collections.<String>reverseOrder());
        Cursor c = getContentResolver().query(DocumentsContract.buildChildDocumentsUriUsingTree(tree, id),
                new String[]{Document.COLUMN_DISPLAY_NAME, Document.COLUMN_DOCUMENT_ID}, null, null, null);
        if (c == null) return found;
        while (c.moveToNext()) found.put(c.getString(0), c.getString(1));
        c.close();
        return found;
    }

    /** Copies and returns the SHA-256 of what was copied. Closes the input only. */
    private static String copy(InputStream in, OutputStream out) throws Exception {
        MessageDigest digest = MessageDigest.getInstance("SHA-256");
        try {
            byte[] buffer = new byte[1 << 18];
            int n;
            while ((n = in.read(buffer)) > 0) {
                out.write(buffer, 0, n);
                digest.update(buffer, 0, n);
            }
        } finally {
            in.close();
        }
        StringBuilder hex = new StringBuilder();
        for (byte b : digest.digest()) hex.append(String.format("%02x", b & 255));
        return hex.toString();
    }

    private void backUp() throws Exception {
        if (chosen.isEmpty()) throw new IOException("No apps selected. Tap Back up again.");
        String folder = create(root, "kackup-" + new SimpleDateFormat("yyyyMMdd-HHmmss", Locale.US).format(new Date()), Document.MIME_TYPE_DIR);
        PackageManager pm = getPackageManager();
        JSONArray apps = new JSONArray();
        for (ApplicationInfo info : pm.getInstalledApplications(0)) {
            if ((info.flags & ApplicationInfo.FLAG_SYSTEM) != 0 || info.packageName.equals(getPackageName())) continue;
            if (!chosen.contains(info.packageName)) continue;
            try {
                List<String> files = new ArrayList<String>();
                files.add(info.sourceDir);
                if (info.splitSourceDirs != null) files.addAll(Arrays.asList(info.splitSourceDirs));
                String dir = create(folder, info.packageName, Document.MIME_TYPE_DIR);
                JSONArray splits = new JSONArray();
                JSONObject hashes = new JSONObject();
                for (String path : files) {
                    String name = new File(path).getName();
                    String file = create(dir, name, "application/octet-stream");
                    OutputStream out = getContentResolver().openOutputStream(uri(file));
                    try {
                        String rel = info.packageName + "/" + name;
                        hashes.put(rel, copy(new FileInputStream(path), out));
                        splits.put(rel);
                    } finally {
                        out.close();
                    }
                }
                apps.put(new JSONObject().put("name", pm.getApplicationLabel(info).toString())
                        .put("packageName", info.packageName).put("splits", splits).put("sha256", hashes));
                say("OK " + info.packageName);
            } catch (Exception e) {
                say("FAILED " + info.packageName + ": " + e.getMessage());
            }
        }
        OutputStream out = getContentResolver().openOutputStream(uri(create(folder, "kackup-manifest.json", "application/octet-stream")));
        try {
            out.write(new JSONObject().put("app", "Kackup & Kestore").put("schemaVersion", 1).put("apps", apps).toString(2).getBytes("UTF-8"));
        } finally {
            out.close();
        }
        say("Backup finished: " + apps.length() + " apps.");
        busy(false);
    }

    /** Reads the manifest in the chosen folder, or in the newest backup folder inside it. */
    private void load() throws Exception {
        Map<String, String> files = children(root);
        if (!files.containsKey("kackup-manifest.json")) {
            for (Map.Entry<String, String> e : files.entrySet()) {
                if (e.getKey().startsWith("kackup") && children(e.getValue()).containsKey("kackup-manifest.json")) {
                    root = e.getValue();
                    files = children(root);
                    break;
                }
            }
        }
        String manifest = files.get("kackup-manifest.json");
        if (manifest == null) throw new IOException("No kackup-manifest.json in that folder");
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        copy(getContentResolver().openInputStream(uri(manifest)), bytes);
        JSONArray apps = new JSONObject(bytes.toString("UTF-8")).getJSONArray("apps");
        queue.clear();
        for (int i = 0; i < apps.length(); i++) queue.add(apps.getJSONObject(i));
        next();
    }

    /** Installs one app at a time. Runs off the main thread. */
    private void next() {
        JSONObject app = queue.poll();
        if (app == null) {
            say("Restore finished.");
            busy(false);
            return;
        }
        current = app.optString("packageName");
        try {
            getPackageManager().getPackageInfo(current, 0);
            say("Already installed, skipped: " + current);
            next();
            return;
        } catch (PackageManager.NameNotFoundException missing) {
            // not installed: restore it
        }
        PackageInstaller installer = getPackageManager().getPackageInstaller();
        PackageInstaller.Session session = null;
        try {
            JSONArray splits = app.getJSONArray("splits");
            JSONObject hashes = app.optJSONObject("sha256");
            int id = installer.createSession(new PackageInstaller.SessionParams(PackageInstaller.SessionParams.MODE_FULL_INSTALL));
            session = installer.openSession(id);
            for (int i = 0; i < splits.length(); i++) {
                String rel = splits.getString(i), file = root;
                for (String part : rel.split("[/\\\\]")) {
                    file = children(file).get(part);
                    if (file == null) throw new IOException("Missing " + rel);
                }
                OutputStream out = session.openWrite("part" + i + ".apk", 0, -1);
                try {
                    String hash = copy(getContentResolver().openInputStream(uri(file)), out);
                    session.fsync(out);
                    if (hashes != null && hashes.has(rel) && !hash.equals(hashes.getString(rel)))
                        throw new IOException("File changed or damaged: " + rel);
                } finally {
                    out.close();
                }
            }
            Intent reply = new Intent(this, MainActivity.class).putExtra("token", token);
            // 0x02000000 is FLAG_MUTABLE: the installer must add the status to this intent.
            session.commit(PendingIntent.getActivity(this, id, reply,
                    PendingIntent.FLAG_UPDATE_CURRENT | 0x02000000).getIntentSender());
            session.close();
        } catch (Exception e) {
            if (session != null) session.abandon();
            say("FAILED " + current + ": " + e.getMessage());
            next();
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        if (!token.equals(intent.getStringExtra("token"))) return;
        int status = intent.getIntExtra(PackageInstaller.EXTRA_STATUS, PackageInstaller.STATUS_FAILURE);
        if (status == PackageInstaller.STATUS_PENDING_USER_ACTION) {
            startActivity((Intent) intent.getParcelableExtra(Intent.EXTRA_INTENT));
            return;
        }
        say(status == PackageInstaller.STATUS_SUCCESS ? "Installed " + current
                : "FAILED " + current + ": " + intent.getStringExtra(PackageInstaller.EXTRA_STATUS_MESSAGE));
        new Thread(new Runnable() {
            public void run() { next(); }
        }).start();
    }
}
