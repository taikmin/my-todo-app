package com.taikmin.voicetodo;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertTrue;

import java.time.LocalDate;
import java.time.LocalDateTime;
import java.util.Arrays;

import org.junit.Test;

public class TodoFactoryTest {

    private static final LocalDateTime NOW = LocalDateTime.of(2026, 12, 9, 8, 5);

    @Test
    public void joinsSpeechPieces() {
        assertEquals("내일 점심 김민수 팀장님 밥",
                TodoFactory.joinSpeech(Arrays.asList(" 내일 점심 ", "", null, "김민수  팀장님 밥")));
    }

    @Test
    public void dueDateIsSevenDaysLater() {
        assertEquals("2026-12-16", TodoFactory.dueDate(LocalDate.of(2026, 12, 9)));
        assertEquals("2027-01-03", TodoFactory.dueDate(LocalDate.of(2026, 12, 27)));
    }

    @Test
    public void rawTitleHasPrefix() {
        assertEquals("(정리 안 됨) 치과 예약", TodoFactory.rawTitle("  치과 예약 "));
    }

    @Test
    public void jsonMatchesTodosTable() {
        String json = TodoFactory.toJson("id-1", "우유 \"두 개\" 사기", NOW);
        assertEquals("{\"id\":\"id-1\",\"title\":\"(정리 안 됨) 우유 \\\"두 개\\\" 사기\","
                + "\"priority\":\"보통\",\"due_date\":\"2026-12-16\",\"done\":false,"
                + "\"created_at\":\"2026-12-09 08:05\"}", json);
    }

    @Test
    public void quoteEscapesControlChars() {
        assertEquals("\"a\\nb\\\\c\\u0001\"", TodoFactory.quote("a\nb\\c\u0001"));
    }

    @Test
    public void longSpeechIsCut() {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < 2000; i++) sb.append('가');
        String title = TodoFactory.rawTitle(sb.toString());
        assertTrue(title.length() <= TodoFactory.RAW_PREFIX.length() + 1 + TodoFactory.MAX_SPEECH_LEN);
    }
}
