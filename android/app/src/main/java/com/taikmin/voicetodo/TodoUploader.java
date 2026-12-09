package com.taikmin.voicetodo;

import android.content.Context;
import android.content.SharedPreferences;

import org.json.JSONArray;
import org.json.JSONException;

import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.nio.charset.StandardCharsets;

/**
 * 할일을 Supabase `todos` 표에 넣는다. 인터넷이 안 되면 폰에 보관했다가 다음에 다시 올린다.
 * 네트워크를 쓰므로 반드시 백그라운드 스레드에서 호출할 것.
 */
final class TodoUploader {

    private static final String PREFS = "pending";
    private static final String KEY = "todos";
    private static final int TIMEOUT_MS = 15000;

    private final SharedPreferences prefs;

    TodoUploader(Context context) {
        prefs = context.getSharedPreferences(PREFS, Context.MODE_PRIVATE);
    }

    /** 결과: 올린 개수, 아직 폰에 남은 개수. */
    static final class Result {
        final int uploaded;
        final int pending;
        final String error;
        Result(int uploaded, int pending, String error) {
            this.uploaded = uploaded;
            this.pending = pending;
            this.error = error;
        }
    }

    /** 새 할일(있으면)을 대기열에 넣고, 대기열 전체를 올려 본다. */
    synchronized Result saveAndFlush(String newTodoJson) {
        JSONArray queue = load();
        if (newTodoJson != null) {
            queue.put(newTodoJson);
            store(queue); // 먼저 폰에 저장 → 앱이 꺼져도 사라지지 않음
        }
        JSONArray left = new JSONArray();
        int uploaded = 0;
        boolean offline = false;
        String error = null;
        for (int i = 0; i < queue.length(); i++) {
            String json = queue.optString(i, null);
            if (json == null) continue;
            if (!offline) {
                try {
                    insert(json);
                    uploaded++;
                    continue;
                } catch (DuplicateException e) {
                    uploaded++; // 이미 올라간 항목 (지난번 응답만 못 받음)
                    continue;
                } catch (IOException e) {
                    error = e.getMessage();
                    offline = true; // 하나 실패하면 나머지는 다음에
                }
            }
            left.put(json);
        }
        store(left);
        return new Result(uploaded, left.length(), error);
    }

    int pendingCount() {
        return load().length();
    }

    private JSONArray load() {
        try {
            return new JSONArray(prefs.getString(KEY, "[]"));
        } catch (JSONException e) {
            return new JSONArray();
        }
    }

    private void store(JSONArray queue) {
        prefs.edit().putString(KEY, queue.toString()).commit();
    }

    static final class DuplicateException extends IOException {
        DuplicateException(String msg) { super(msg); }
    }

    private static void insert(String json) throws IOException {
        String base = BuildConfig.SUPABASE_URL;
        if (base.isEmpty() || BuildConfig.SUPABASE_KEY.isEmpty()) {
            throw new IOException("Supabase 설정이 없습니다");
        }
        if (base.endsWith("/")) base = base.substring(0, base.length() - 1);
        HttpURLConnection conn = (HttpURLConnection) new URL(base + "/rest/v1/todos").openConnection();
        try {
            conn.setConnectTimeout(TIMEOUT_MS);
            conn.setReadTimeout(TIMEOUT_MS);
            conn.setRequestMethod("POST");
            conn.setDoOutput(true);
            conn.setRequestProperty("apikey", BuildConfig.SUPABASE_KEY);
            conn.setRequestProperty("Authorization", "Bearer " + BuildConfig.SUPABASE_KEY);
            conn.setRequestProperty("Content-Type", "application/json; charset=utf-8");
            conn.setRequestProperty("Prefer", "return=minimal");
            byte[] body = json.getBytes(StandardCharsets.UTF_8);
            try (OutputStream out = conn.getOutputStream()) {
                out.write(body);
            }
            int code = conn.getResponseCode();
            if (code == 409) throw new DuplicateException("이미 있음");
            if (code < 200 || code >= 300) {
                throw new IOException("Supabase 오류 " + code + ": " + readError(conn));
            }
        } finally {
            conn.disconnect();
        }
    }

    private static String readError(HttpURLConnection conn) {
        try (InputStream in = conn.getErrorStream()) {
            if (in == null) return "";
            byte[] buf = new byte[500];
            int n = in.read(buf);
            return n > 0 ? new String(buf, 0, n, StandardCharsets.UTF_8) : "";
        } catch (IOException e) {
            return "";
        }
    }
}
