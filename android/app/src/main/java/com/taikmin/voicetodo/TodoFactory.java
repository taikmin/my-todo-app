package com.taikmin.voicetodo;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.time.format.DateTimeFormatter;
import java.util.UUID;

/**
 * 말한 내용으로 Supabase `todos` 한 줄(JSON)을 만든다. (안드로이드에 의존하지 않아 단위 테스트 가능)
 *
 * - 제목: "(정리 안 됨) 원문" — 나중에 Streamlit 앱의 Claude가 정리본으로 바꾼다.
 * - 우선순위: 보통 / 마감일: 말한 날 + 7일 / 완료: false
 */
public final class TodoFactory {

    public static final String RAW_PREFIX = "(정리 안 됨)";
    public static final String DEFAULT_PRIORITY = "보통";
    public static final int DEFAULT_DUE_DAYS = 7;
    public static final int MAX_SPEECH_LEN = 1000;

    private static final DateTimeFormatter CREATED_FMT = DateTimeFormatter.ofPattern("yyyy-MM-dd HH:mm");

    private TodoFactory() {}

    /** 여러 번 끊어 말한 조각을 한 문장으로 합친다. 빈 조각과 중복 공백은 없앤다. */
    public static String joinSpeech(Iterable<String> parts) {
        StringBuilder sb = new StringBuilder();
        for (String p : parts) {
            if (p == null) continue;
            String t = p.trim();
            if (t.isEmpty()) continue;
            if (sb.length() > 0) sb.append(' ');
            sb.append(t);
        }
        return sb.toString().replaceAll("\\s+", " ").trim();
    }

    public static String rawTitle(String speech) {
        String s = speech == null ? "" : speech.trim();
        if (s.length() > MAX_SPEECH_LEN) s = s.substring(0, MAX_SPEECH_LEN);
        return RAW_PREFIX + " " + s;
    }

    public static String dueDate(LocalDate today) {
        return today.plusDays(DEFAULT_DUE_DAYS).toString();
    }

    public static String createdAt(LocalDateTime now) {
        return now.format(CREATED_FMT);
    }

    /** Supabase REST에 보낼 JSON 객체 문자열. */
    public static String toJson(String speech, LocalDateTime now) {
        return toJson(UUID.randomUUID().toString(), speech, now);
    }

    static String toJson(String id, String speech, LocalDateTime now) {
        return "{"
                + "\"id\":" + quote(id) + ","
                + "\"title\":" + quote(rawTitle(speech)) + ","
                + "\"priority\":" + quote(DEFAULT_PRIORITY) + ","
                + "\"due_date\":" + quote(dueDate(now.toLocalDate())) + ","
                + "\"done\":false,"
                + "\"created_at\":" + quote(createdAt(now))
                + "}";
    }

    static String quote(String s) {
        StringBuilder sb = new StringBuilder("\"");
        for (int i = 0; i < s.length(); i++) {
            char c = s.charAt(i);
            switch (c) {
                case '"': sb.append("\\\""); break;
                case '\\': sb.append("\\\\"); break;
                case '\n': sb.append("\\n"); break;
                case '\r': sb.append("\\r"); break;
                case '\t': sb.append("\\t"); break;
                default:
                    if (c < 0x20) sb.append(String.format("\\u%04x", (int) c));
                    else sb.append(c);
            }
        }
        return sb.append('"').toString();
    }
}
