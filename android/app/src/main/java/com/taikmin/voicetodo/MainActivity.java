package com.taikmin.voicetodo;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Build;
import android.os.Bundle;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.speech.RecognitionListener;
import android.speech.RecognizerIntent;
import android.speech.SpeechRecognizer;
import android.util.TypedValue;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Button;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.time.LocalDateTime;
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/**
 * 음성 할일 — 열리면 바로 듣고, 말이 끝나면 원문을 즉시 저장한 뒤
 * Streamlit 앱(`?tidy=1`)을 화면 뒤에서 열어 Claude가 정리하게 하고 저절로 닫힌다.
 */
public class MainActivity extends Activity implements RecognitionListener {

    /** 말을 멈춘 뒤 이만큼 조용하면 끝난 것으로 본다. */
    private static final long SILENCE_MS = 4000;
    /** 아무 말도 없이 이만큼 지나면 멈춘다. */
    private static final long NOTHING_MS = 15000;
    /** Claude 정리를 기다리는 최대 시간 (Streamlit이 잠들어 있으면 깨우는 데 시간이 걸림). */
    private static final long TIDY_TIMEOUT_MS = 90000;
    private static final int REQ_MIC = 1;

    private enum State { LISTENING, SAVING, TIDYING, IDLE }

    private final Handler ui = new Handler(Looper.getMainLooper());
    private final ExecutorService io = Executors.newSingleThreadExecutor();
    private final List<String> pieces = new ArrayList<>();
    private String partial = "";
    private long lastHeardAt;
    private long listenStartedAt;
    private long tidyStartedAt;
    private boolean finishing;
    private State state = State.IDLE;

    private SpeechRecognizer recognizer;
    private Intent recognizerIntent;
    private TodoUploader uploader;

    private TextView statusView;
    private TextView transcriptView;
    private Button mainButton;
    private Button cancelButton;
    private WebView web;

    // ------------------------------------------------------------------ 생명주기

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        if (Build.VERSION.SDK_INT >= 27) {
            setShowWhenLocked(true);
            setTurnScreenOn(true);
        }
        buildUi();
        uploader = new TodoUploader(this);
        recognizerIntent = makeRecognizerIntent();

        // 지난번에 인터넷이 안 돼서 폰에 남아 있던 할일이 있으면 지금 올린다
        io.execute(() -> uploader.saveAndFlush(null));

        if (checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
            startSession();
        } else {
            statusView.setText("마이크 권한을 허용해 주세요");
            requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, REQ_MIC);
        }
    }

    @Override
    public void onRequestPermissionsResult(int requestCode, String[] permissions, int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != REQ_MIC) return;
        if (results.length > 0 && results[0] == PackageManager.PERMISSION_GRANTED) {
            startSession();
        } else {
            statusView.setText("마이크 권한이 없어서 들을 수 없어요.\n설정 > 애플리케이션 > 음성 할일 > 권한에서 허용해 주세요.");
            mainButton.setText("닫기");
            state = State.IDLE;
        }
    }

    @Override
    protected void onStop() {
        super.onStop();
        // 듣는 도중에 다른 화면으로 나가면, 들은 데까지라도 저장한다
        if (state == State.LISTENING && !isChangingConfigurations()) {
            if (hasText()) saveNow();
            else {
                cancelRecognizer();
                state = State.IDLE;
            }
        }
    }

    @Override
    protected void onRestart() {
        super.onRestart();
        if (state == State.IDLE && !hasText()) startSession();
    }

    @Override
    protected void onDestroy() {
        ui.removeCallbacksAndMessages(null);
        if (recognizer != null) {
            recognizer.destroy();
            recognizer = null;
        }
        if (web != null) {
            web.destroy();
            web = null;
        }
        io.shutdown(); // 진행 중인 저장은 끝까지 마친다
        super.onDestroy();
    }

    // ------------------------------------------------------------------ 듣기

    private Intent makeRecognizerIntent() {
        Intent i = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE, "ko-KR");
        i.putExtra(RecognizerIntent.EXTRA_LANGUAGE_PREFERENCE, "ko-KR");
        i.putExtra(RecognizerIntent.EXTRA_PARTIAL_RESULTS, true);
        i.putExtra(RecognizerIntent.EXTRA_MAX_RESULTS, 1);
        i.putExtra(RecognizerIntent.EXTRA_CALLING_PACKAGE, getPackageName());
        i.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_COMPLETE_SILENCE_LENGTH_MILLIS, 3000L);
        i.putExtra(RecognizerIntent.EXTRA_SPEECH_INPUT_POSSIBLY_COMPLETE_SILENCE_LENGTH_MILLIS, 3000L);
        return i;
    }

    private void startSession() {
        pieces.clear();
        partial = "";
        finishing = false;
        transcriptView.setText("");
        cancelButton.setText("취소");
        if (!SpeechRecognizer.isRecognitionAvailable(this)) {
            statusView.setText("이 폰에서 음성 인식을 쓸 수 없어요.\n(Google 음성 인식 또는 삼성 음성 입력이 필요해요)");
            mainButton.setText("닫기");
            state = State.IDLE;
            return;
        }
        if (recognizer == null) {
            recognizer = SpeechRecognizer.createSpeechRecognizer(this);
            recognizer.setRecognitionListener(this);
        }
        state = State.LISTENING;
        listenStartedAt = lastHeardAt = SystemClock.elapsedRealtime();
        statusView.setText("듣고 있어요…\n말을 마치면 잠시 기다리거나 버튼을 누르세요");
        mainButton.setText("끝\n저장");
        listen();
        ui.removeCallbacks(ticker);
        ui.postDelayed(ticker, 300);
    }

    private final Runnable listenRunnable = this::listen;

    private void listen() {
        if (state != State.LISTENING || recognizer == null) return;
        try {
            recognizer.startListening(recognizerIntent);
        } catch (RuntimeException e) {
            ui.postDelayed(listenRunnable, 500);
        }
    }

    private final Runnable ticker = new Runnable() {
        @Override
        public void run() {
            if (state != State.LISTENING || finishing) return;
            long now = SystemClock.elapsedRealtime();
            if (hasText() && now - lastHeardAt > SILENCE_MS) {
                finishListening();
                return;
            }
            if (!hasText() && now - listenStartedAt > NOTHING_MS) {
                cancelRecognizer();
                state = State.IDLE;
                statusView.setText("아무 말도 못 들었어요");
                mainButton.setText("다시\n말하기");
                cancelButton.setText("닫기");
                return;
            }
            ui.postDelayed(this, 300);
        }
    };

    private void finishListening() {
        if (state != State.LISTENING || finishing) return;
        finishing = true;
        statusView.setText("저장하는 중…");
        try {
            recognizer.stopListening(); // 마지막 결과(onResults)를 받은 뒤 저장
        } catch (RuntimeException ignored) {
        }
        ui.postDelayed(saveRunnable, 1500); // 결과가 안 오면 들은 데까지 저장
    }

    private boolean hasText() {
        return !pieces.isEmpty() || !partial.isEmpty();
    }

    private void showTranscript() {
        List<String> all = new ArrayList<>(pieces);
        all.add(partial);
        transcriptView.setText(TodoFactory.joinSpeech(all));
    }

    private static String best(Bundle results) {
        if (results == null) return "";
        ArrayList<String> list = results.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
        return (list == null || list.isEmpty() || list.get(0) == null) ? "" : list.get(0).trim();
    }

    private void cancelRecognizer() {
        ui.removeCallbacks(listenRunnable);
        if (recognizer != null) {
            try {
                recognizer.cancel();
            } catch (RuntimeException ignored) {
            }
        }
    }

    // RecognitionListener ----------------------------------------------

    @Override public void onReadyForSpeech(Bundle params) {}
    @Override public void onBufferReceived(byte[] buffer) {}
    @Override public void onEvent(int eventType, Bundle params) {}

    @Override
    public void onBeginningOfSpeech() {
        lastHeardAt = SystemClock.elapsedRealtime();
    }

    @Override
    public void onRmsChanged(float rmsdB) {
        if (state != State.LISTENING) return;
        float s = 1f + Math.max(0f, Math.min(rmsdB, 10f)) / 40f;
        mainButton.setScaleX(s);
        mainButton.setScaleY(s);
    }

    @Override
    public void onEndOfSpeech() {
        mainButton.setScaleX(1f);
        mainButton.setScaleY(1f);
    }

    @Override
    public void onPartialResults(Bundle partialResults) {
        if (state != State.LISTENING) return;
        String p = best(partialResults);
        if (!p.isEmpty()) {
            partial = p;
            lastHeardAt = SystemClock.elapsedRealtime();
            showTranscript();
        }
    }

    @Override
    public void onResults(Bundle results) {
        if (state != State.LISTENING) return;
        String r = best(results);
        if (r.isEmpty()) r = partial;
        if (!r.isEmpty()) {
            pieces.add(r);
            lastHeardAt = SystemClock.elapsedRealtime();
        }
        partial = "";
        showTranscript();
        if (finishing) saveNow();
        else listen(); // 무전기처럼 말이 잠깐 끊겨도 계속 듣는다
    }

    @Override
    public void onError(int error) {
        if (state != State.LISTENING) return;
        if (!partial.isEmpty()) { // 일부 인식기는 부분 결과 뒤에 오류로 끝남
            pieces.add(partial);
            partial = "";
            showTranscript();
        }
        if (finishing) {
            saveNow();
            return;
        }
        if (error == SpeechRecognizer.ERROR_INSUFFICIENT_PERMISSIONS) {
            state = State.IDLE;
            statusView.setText("마이크 권한이 없어요");
            mainButton.setText("닫기");
            return;
        }
        boolean busy = error == SpeechRecognizer.ERROR_RECOGNIZER_BUSY || error == SpeechRecognizer.ERROR_CLIENT;
        if (busy) cancelRecognizer();
        ui.postDelayed(listenRunnable, busy ? 400 : 50);
    }

    // ------------------------------------------------------------------ 저장

    private final Runnable saveRunnable = this::saveNow;

    private void saveNow() {
        if (state != State.LISTENING) return;
        ui.removeCallbacks(saveRunnable);
        ui.removeCallbacks(ticker);
        state = State.SAVING;
        cancelRecognizer();
        mainButton.setScaleX(1f);
        mainButton.setScaleY(1f);
        if (!partial.isEmpty()) {
            pieces.add(partial);
            partial = "";
        }
        String speech = TodoFactory.joinSpeech(pieces);
        transcriptView.setText(speech);
        if (speech.isEmpty()) {
            state = State.IDLE;
            statusView.setText("아무 말도 못 들었어요");
            mainButton.setText("다시\n말하기");
            cancelButton.setText("닫기");
            return;
        }
        statusView.setText("저장하는 중…");
        mainButton.setText("…");
        String json = TodoFactory.toJson(speech, LocalDateTime.now());
        io.execute(() -> {
            TodoUploader.Result r = uploader.saveAndFlush(json);
            ui.post(() -> onSaved(r));
        });
    }

    private void onSaved(TodoUploader.Result r) {
        if (isFinishing() || isDestroyed()) return;
        if (r.pending > 0) {
            state = State.IDLE;
            String msg = "인터넷이 안 돼서 폰에 보관했어요.\n다음에 앱을 열면 올라가요.";
            if (r.error != null && r.error.startsWith("Supabase 오류")) msg = "저장 실패 (폰에 보관함)\n" + r.error;
            statusView.setText(msg);
            mainButton.setText("닫기");
            cancelButton.setText("닫기");
            ui.postDelayed(this::close, 6000);
            return;
        }
        statusView.setText("저장했어요 ✓\nClaude가 정리하는 중…");
        mainButton.setText("닫기");
        cancelButton.setText("닫기 (정리는 나중에)");
        startTidy();
    }

    // ------------------------------------------------------------------ Claude 정리 (Streamlit ?tidy=1)

    private static final String TIDY_JS =
            "(function(){function scan(d){try{var t=d.body?d.body.innerText:'';"
            + "if(t.indexOf('TIDY_DONE')>=0)return 'done';"
            + "var b=d.querySelectorAll('button');for(var i=0;i<b.length;i++){"
            + "if(/back up|wake/i.test(b[i].innerText)){b[i].click();return 'waking';}}"
            + "var f=d.querySelectorAll('iframe');for(var j=0;j<f.length;j++){"
            + "try{var r=scan(f[j].contentDocument);if(r)return r;}catch(e){}}}catch(e){}return '';}"
            + "return scan(document);})()";

    private void startTidy() {
        String base = BuildConfig.STREAMLIT_URL;
        if (base.isEmpty()) {
            ui.postDelayed(this::close, 1500);
            return;
        }
        if (base.endsWith("/")) base = base.substring(0, base.length() - 1);
        state = State.TIDYING;
        tidyStartedAt = SystemClock.elapsedRealtime();
        web.loadUrl(base + "/?tidy=1");
        ui.postDelayed(tidyPoll, 2000);
    }

    private final Runnable tidyPoll = new Runnable() {
        @Override
        public void run() {
            if (state != State.TIDYING || web == null) return;
            if (SystemClock.elapsedRealtime() - tidyStartedAt > TIDY_TIMEOUT_MS) {
                state = State.IDLE;
                statusView.setText("저장했어요 ✓\n정리는 다음에 할일 앱을 열 때 돼요");
                ui.postDelayed(MainActivity.this::close, 2500);
                return;
            }
            web.evaluateJavascript(TIDY_JS, value -> {
                if (state != State.TIDYING) return;
                if (value != null && value.contains("done")) {
                    state = State.IDLE;
                    statusView.setText("저장하고 정리했어요 ✓");
                    ui.postDelayed(MainActivity.this::close, 1200);
                } else {
                    if (value != null && value.contains("waking")) {
                        statusView.setText("저장했어요 ✓\n할일 앱을 깨우는 중… (조금 걸려요)");
                    }
                    ui.postDelayed(tidyPoll, 1000);
                }
            });
        }
    };

    private void close() {
        if (!isFinishing()) finishAndRemoveTask();
    }

    // ------------------------------------------------------------------ 화면

    private int dp(float v) {
        return (int) TypedValue.applyDimension(TypedValue.COMPLEX_UNIT_DIP, v, getResources().getDisplayMetrics());
    }

    private void buildUi() {
        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.parseColor("#111318"));

        LinearLayout col = new LinearLayout(this);
        col.setOrientation(LinearLayout.VERTICAL);
        col.setGravity(Gravity.CENTER_HORIZONTAL);
        col.setPadding(dp(24), dp(72), dp(24), dp(48));

        statusView = new TextView(this);
        statusView.setTextColor(Color.WHITE);
        statusView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 22);
        statusView.setGravity(Gravity.CENTER);
        statusView.setTypeface(Typeface.DEFAULT_BOLD);
        col.addView(statusView, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        transcriptView = new TextView(this);
        transcriptView.setTextColor(Color.parseColor("#C9CDD6"));
        transcriptView.setTextSize(TypedValue.COMPLEX_UNIT_SP, 20);
        transcriptView.setGravity(Gravity.CENTER);
        transcriptView.setPadding(0, dp(24), 0, dp(24));
        LinearLayout.LayoutParams tlp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f);
        col.addView(transcriptView, tlp);

        mainButton = new Button(this);
        mainButton.setAllCaps(false);
        mainButton.setTextColor(Color.WHITE);
        mainButton.setTextSize(TypedValue.COMPLEX_UNIT_SP, 26);
        mainButton.setTypeface(Typeface.DEFAULT_BOLD);
        GradientDrawable circle = new GradientDrawable();
        circle.setShape(GradientDrawable.OVAL);
        circle.setColor(Color.parseColor("#E5484D"));
        mainButton.setBackground(circle);
        mainButton.setOnClickListener(v -> onMainButton());
        LinearLayout.LayoutParams blp = new LinearLayout.LayoutParams(dp(190), dp(190));
        blp.gravity = Gravity.CENTER_HORIZONTAL;
        col.addView(mainButton, blp);

        cancelButton = new Button(this);
        cancelButton.setAllCaps(false);
        cancelButton.setText("취소");
        cancelButton.setTextColor(Color.parseColor("#9AA0AA"));
        cancelButton.setTextSize(TypedValue.COMPLEX_UNIT_SP, 18);
        cancelButton.setBackgroundColor(Color.TRANSPARENT);
        cancelButton.setOnClickListener(v -> {
            if (state == State.LISTENING) {
                state = State.IDLE;
                cancelRecognizer();
            }
            close();
        });
        LinearLayout.LayoutParams clp = new LinearLayout.LayoutParams(ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        clp.gravity = Gravity.CENTER_HORIZONTAL;
        clp.topMargin = dp(24);
        col.addView(cancelButton, clp);

        root.addView(col, new FrameLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));

        // Streamlit 정리 페이지를 여는 보이지 않는 브라우저
        web = new WebView(this);
        WebSettings ws = web.getSettings();
        ws.setJavaScriptEnabled(true);
        ws.setDomStorageEnabled(true);
        web.setWebViewClient(new WebViewClient());
        web.setAlpha(0f);
        web.setFocusable(false);
        root.addView(web, 0, new FrameLayout.LayoutParams(dp(360), dp(640)));
        web.setVisibility(View.VISIBLE);

        setContentView(root);
    }

    private void onMainButton() {
        switch (state) {
            case LISTENING:
                finishListening();
                break;
            case IDLE:
                if (!hasText() && SpeechRecognizer.isRecognitionAvailable(this)
                        && checkSelfPermission(Manifest.permission.RECORD_AUDIO) == PackageManager.PERMISSION_GRANTED) {
                    startSession();
                } else {
                    close();
                }
                break;
            case TIDYING:
                close();
                break;
            default:
                break;
        }
    }
}
