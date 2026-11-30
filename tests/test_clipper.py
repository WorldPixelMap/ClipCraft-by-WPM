"""Unit and integration tests for Local ClipCraft by WPM."""

from __future__ import annotations

import json
import subprocess
import tempfile
import unittest
from pathlib import Path

from app.caption_engine import (
    _merge_indic_word_tokens,
    _words_match_requested_language,
    align_edited_text_to_words,
    devanagari_to_hinglish,
    get_clip_words,
    is_offline_model_cached,
    parse_custom_script_or_srt,
    remap_words_after_jump_cuts,
    write_highlighted_ass_and_srt,
)
from app.face_tracker import (
    _build_active_intervals,
    build_ffmpeg_lerp_expr,
    is_face_model_cached,
    track_corner_streamer_face,
    track_main_speaker_9_16,
)
from app.main import (
    create_clip_job,
    create_local_clip_job,
    delete_job_output,
    get_local_ai_status,
    get_ollama_status,
    health_check,
    inspect_source_video,
    list_active_queue,
    wipe_source_cache,
)
from app.models import (
    MAX_CLIPS_PER_JOB,
    AspectRatio,
    CaptionEngineMode,
    CaptionLanguage,
    CaptionPosition,
    CaptionStyle,
    ClipRequest,
    ClipUpdateRequest,
    CornerPosition,
    EncoderMode,
    HighlightColor,
    InspectRequest,
    MomentCandidate,
    QualityPreset,
    SpeechModelPreset,
    SplitCamPosition,
    TranscriptSegment,
    WordTimestamp,
)
from app.moment_detector import (
    _find_pause_points,
    analyze_audio_signal,
    compute_speech_keep_intervals,
    detect_best_moments,
)
from app.ollama_service import (
    check_lmstudio_status,
    enhance_social_hook_with_ollama,
    format_ai_label,
    parse_provider_and_model,
    score_moments_with_local_ai,
    score_topic_relevance,
)
from app.pipeline import OUTPUT_DIR, job_manager
from app.social_suggester import generate_best_hook_banner, suggest_social_metadata
from app.video_renderer import _cam_source_crop, _pip_dimensions, detect_available_encoders, probe_video, render_clip
from app.youtube_auth import cookies_to_netscape_text, find_chromium_browser
from app.youtube_service import (
    VideoInspection,
    _base_ydl_opts,
    _build_inspection_from_info,
    _capture_live_stream_ffmpeg,
    _probe_stream_starts,
    _select_caption_languages,
    _wrap_dvr_fragments_for_capture,
    download_video_and_captions,
    find_ffmpeg_dir,
    find_node_exe,
    format_ytdlp_error,
    parse_json3_subtitles,
    parse_vtt_subtitles,
    validate_video_url,
    validate_youtube_url,
)


def _ffmpeg_exe() -> str:
    ffdir = find_ffmpeg_dir()
    return str(Path(ffdir) / "ffmpeg.exe") if ffdir else "ffmpeg"


class TestUrlAndSubtitles(unittest.TestCase):
    def test_validate_youtube_and_multiplatform_urls(self) -> None:
        self.assertEqual(
            validate_youtube_url("https://youtu.be/jNQXAC9IVRw?t=5"),
            "https://www.youtube.com/watch?v=jNQXAC9IVRw",
        )
        self.assertEqual(
            validate_youtube_url("https://www.youtube.com/shorts/abcdefghijk"),
            "https://www.youtube.com/watch?v=abcdefghijk",
        )
        self.assertEqual(
            validate_youtube_url("youtube.com/watch?v=dQw4w9WgXcQ&list=PL123"),
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        )
        twitch_url, twitch_plat = validate_video_url("https://www.twitch.tv/videos/123456789")
        self.assertEqual((twitch_url, twitch_plat), ("https://www.twitch.tv/videos/123456789", "Twitch"))

        kick_url, kick_plat = validate_video_url("https://kick.com/streamer/clips/clip_123")
        self.assertEqual(kick_plat, "Kick")
        self.assertTrue(kick_url.startswith("https://kick.com/"))

        with self.assertRaises(ValueError):
            validate_video_url("http://127.0.0.1:8000/secret")
        with self.assertRaises(ValueError):
            validate_video_url("http://localhost/admin")

        friendly = format_ytdlp_error(RuntimeError("Sign in to confirm you’re not a bot"), "YouTube")
        self.assertIn("Sign in to YouTube", friendly)

    def test_cdp_cookies_to_netscape_filters_and_detects_auth(self) -> None:
        raw = [
            {"domain": ".youtube.com", "name": "LOGIN_INFO", "value": "tok123", "path": "/", "secure": True, "expires": 1999999999},
            {"domain": ".google.com", "name": "SAPISID", "value": "sap456", "path": "/", "secure": True, "expires": 0},
            {"domain": ".evil.example.com", "name": "TRACK", "value": "secret", "path": "/", "secure": False, "expires": 1999999999},
        ]
        txt, has_auth = cookies_to_netscape_text(raw)
        self.assertTrue(has_auth)
        self.assertIn("# Netscape HTTP Cookie File", txt)
        self.assertIn(".youtube.com\tTRUE\t/\tTRUE\t1999999999\tLOGIN_INFO\ttok123", txt)
        self.assertNotIn("evil.example.com", txt)
        self.assertIsNotNone(find_chromium_browser())
        self.assertIsNotNone(find_node_exe())
        self.assertIn("node", _base_ydl_opts().get("js_runtimes", {}))

    def test_parse_json3_with_word_offsets(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.json3"
            payload = {
                "events": [
                    {
                        "tStartMs": 1000,
                        "dDurationMs": 2000,
                        "segs": [
                            {"utf8": "Here"},
                            {"utf8": " is", "tOffsetMs": 300},
                            {"utf8": " the secret!", "tOffsetMs": 600},
                        ],
                    }
                ]
            }
            p.write_text(json.dumps(payload), encoding="utf-8")
            segs = parse_json3_subtitles(p)
            self.assertEqual(len(segs), 1)
            self.assertTrue(segs[0].has_word_timing)
            self.assertEqual([w.word for w in segs[0].words], ["Here", "is", "the", "secret!"])
            for i in range(len(segs[0].words) - 1):
                self.assertLess(segs[0].words[i].start, segs[0].words[i + 1].start)

    def test_json3_deduplicates_dual_pen_and_zero_width(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "dup.json3"
            payload = {
                "events": [
                    {
                        "tStartMs": 1000,
                        "dDurationMs": 1500,
                        "segs": [
                            {"utf8": "\u200b \u200bWait, ", "pPenId": 3},
                            {"utf8": "is ", "pPenId": 3, "tOffsetMs": 250},
                            {"utf8": "there", "pPenId": 3, "tOffsetMs": 500},
                        ],
                    },
                    {
                        "tStartMs": 1000,
                        "dDurationMs": 1500,
                        "segs": [
                            {"utf8": "\u200b \u200bWait, ", "pPenId": 4},
                            {"utf8": "is ", "pPenId": 4, "tOffsetMs": 250},
                            {"utf8": "there", "pPenId": 4, "tOffsetMs": 500},
                        ],
                    },
                ]
            }
            p.write_text(json.dumps(payload), encoding="utf-8")
            segs = parse_json3_subtitles(p)
            self.assertEqual(len(segs), 1)
            self.assertEqual(segs[0].text, "Wait, is there")
            self.assertNotIn("\u200b", segs[0].text)

    def test_parse_vtt_rolling_and_inline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "test.vtt"
            p.write_text(
                "WEBVTT\n\n"
                "00:00:01.000 --> 00:00:03.000\n"
                "Hello<00:00:01.400><c> world</c><00:00:02.000><c> today</c>\n\n"
                "00:00:03.000 --> 00:00:03.010\n"
                "Hello world today\n\n"
                "00:00:03.010 --> 00:00:05.000\n"
                "Hello world today\n"
                "how<00:00:03.500><c> are</c><00:00:04.000><c> you</c>\n",
                encoding="utf-8",
            )
            segs = parse_vtt_subtitles(p)
            self.assertEqual(len(segs), 2)
            self.assertEqual([w.word for w in segs[0].words], ["Hello", "world", "today"])
            self.assertEqual([w.word for w in segs[1].words], ["how", "are", "you"])


class TestHindiHinglishAndSocial(unittest.TestCase):
    def test_devanagari_to_hinglish_and_social_suggestions(self) -> None:
        out = devanagari_to_hinglish("नमस्ते दोस्तों! आज यह वीडियो बहुत अच्छा है।")
        self.assertIn("aaj", out.lower())
        self.assertIn("yeh", out.lower())
        self.assertIn("accha", out.lower())
        self.assertIn("hai", out.lower())

        moment = MomentCandidate(
            rank=1,
            start=10.0,
            end=45.0,
            duration=35.0,
            score=92.5,
            reasons=["High Vocal Energy", "Strong Opening Hook"],
        )
        social = suggest_social_metadata(
            clip_text="Why do 90% of streamers miss this clutch rotation? Never push alone without vision!",
            video_title="Pro Valorant Clutch Guide",
            channel="WPM Gaming",
            platform="Twitch",
            moment=moment,
            video_tags=["Valorant", "Gaming", "Clutch"],
            caption_language=CaptionLanguage.HINGLISH,
            channel_handle="@wpmgaming",
            channel_url="https://www.twitch.tv/wpmgaming",
            source_url="https://www.twitch.tv/videos/123456789",
        )
        self.assertTrue(len(social.title) <= 72)
        self.assertIn("?", social.title)
        self.assertIn("#Twitch", social.hashtags)
        self.assertIn("#Hinglish", social.hashtags)
        self.assertIn("Credit: WPM Gaming (@wpmgaming)", social.youtube_caption)
        self.assertIn("Credit: WPM Gaming (@wpmgaming)", social.facebook_caption)
        self.assertIn("https://www.twitch.tv/videos/123456789", social.youtube_caption)
        self.assertIn("https://www.twitch.tv/videos/123456789", social.facebook_caption)
        self.assertIn("Title:", social.copy_all_youtube)
        self.assertIn("Title:", social.copy_all_facebook)
        self.assertIn("Clipped with: Local ClipCraft by WPM", social.youtube_caption)
        self.assertIn("https://github.com/WorldPixelMap/ClipCraft-by-WPM", social.youtube_caption)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.youtube_caption)
        self.assertIn("Clipped with: Local ClipCraft by WPM", social.facebook_caption)
        self.assertIn("https://github.com/WorldPixelMap/ClipCraft-by-WPM", social.facebook_caption)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.facebook_caption)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.copy_all_youtube)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.copy_all_facebook)


class TestSyntheticClippingPipeline(unittest.TestCase):
    def test_moment_detection_corner_pip_hindi_and_render(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            src = work / "synth.mp4"
            cmd = [
                _ffmpeg_exe(),
                "-v", "error",
                "-y",
                "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=28",
                "-f", "lavfi", "-i",
                "aevalsrc='if(between(t,8,19),0.7*sin(2*PI*440*t),0.04*sin(2*PI*220*t))':s=44100:d=28",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                "-c:a", "aac",
                str(src),
            ]
            subprocess.run(cmd, check=True)

            segments = [
                TranscriptSegment(text="Welcome to the channel intro.", start=1.0, end=5.5),
                TranscriptSegment(
                    text="Here's why this secret actually changes everything! Never make this mistake.",
                    start=8.2,
                    end=18.2,
                ),
                TranscriptSegment(text="Thanks for watching the outro.", start=21.0, end=26.5),
            ]
            moments, audio = detect_best_moments(
                video_path=src,
                duration=28.0,
                num_clips=2,
                target_duration=10,
                heatmap=[
                    {"start_time": 0.0, "end_time": 8.0, "value": 0.1},
                    {"start_time": 8.0, "end_time": 19.0, "value": 0.95},
                    {"start_time": 19.0, "end_time": 28.0, "value": 0.2},
                ],
                segments=segments,
            )
            self.assertEqual(len(moments), 2)
            self.assertGreaterEqual(moments[0].end, 14.0)
            self.assertLessEqual(moments[0].start, 11.0)

            # Test bounded manual range [start_time, end_time] with multi-clip
            bounded_moments, _ = detect_best_moments(
                video_path=src,
                duration=28.0,
                num_clips=2,
                target_duration=8,
                segments=segments,
                start_time=10.0,
                end_time=25.0,
            )
            self.assertEqual(len(bounded_moments), 2)
            for m in bounded_moments:
                self.assertGreaterEqual(m.start, 10.0)
                self.assertLessEqual(m.end, 25.0)

            # Test start-only manual range [start_time, end of video] with multi-clip
            start_only_moments, _ = detect_best_moments(
                video_path=src,
                duration=28.0,
                num_clips=2,
                target_duration=8,
                segments=segments,
                start_time=12.0,
            )
            self.assertEqual(len(start_only_moments), 2)
            for m in start_only_moments:
                self.assertGreaterEqual(m.start, 12.0)
                self.assertLessEqual(m.end, 28.0)

            words, cap_src, ai_used = get_clip_words(
                video_path=src,
                segments=segments,
                clip_start=moments[0].start,
                clip_end=moments[0].end,
                audio=audio,
                mode=CaptionEngineMode.NO_AI,
                work_dir=work,
                rank=1,
                caption_language=CaptionLanguage.ENGLISH,
            )
            self.assertFalse(ai_used)
            self.assertEqual(cap_src, "youtube_audio_paced")

            ass_path = work / "clip_1.ass"
            srt_path = work / "clip_1.srt"
            write_highlighted_ass_and_srt(
                words=words,
                ass_path=ass_path,
                srt_path=srt_path,
                video_w=720,
                video_h=1280,
                clip_duration=moments[0].duration,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                highlight_color=HighlightColor.YELLOW,
                caption_language=CaptionLanguage.ENGLISH,
                watermark_text="@WPM",
            )
            ass_content = ass_path.read_text(encoding="utf-8")
            self.assertIn("Local ClipCraft by WPM", ass_content)
            self.assertIn("@WPM", ass_content)

            # Test Corner PiP + 9:16 crop + audio boost
            out_mp4 = work / "clip_1.mp4"
            out_jpg = work / "clip_1.jpg"
            src_info = probe_video(src)
            render_clip(
                source_video=src,
                src_info=src_info,
                output_mp4=out_mp4,
                output_thumb=out_jpg,
                start=moments[0].start,
                end=moments[0].end,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                quality=QualityPreset.FAST,
                ass_path=ass_path,
                work_dir=work,
                streamer_cam_source=CornerPosition.BOTTOM_LEFT,
                streamer_cam_target=CornerPosition.TOP_RIGHT,
                audio_boost=True,
            )
            self.assertTrue(out_mp4.exists())
            rendered_info = probe_video(out_mp4)
            self.assertEqual((rendered_info.width, rendered_info.height), (720, 1280))

            # Also verify 9:16-fit blur + Hindi Devanagari ASS burn-in
            hi_ass = work / "clip_hi.ass"
            hi_words = [
                WordTimestamp(word="नमस्ते", start=0.2, end=1.0),
                WordTimestamp(word="दोस्तों", start=1.0, end=2.0),
            ]
            write_highlighted_ass_and_srt(
                words=hi_words,
                ass_path=hi_ass,
                srt_path=None,
                video_w=720,
                video_h=1280,
                clip_duration=5.0,
                aspect_ratio=AspectRatio.VERTICAL_FIT,
                highlight_color=HighlightColor.CYAN,
                caption_language=CaptionLanguage.HINDI,
            )
            self.assertIn("Nirmala UI", hi_ass.read_text(encoding="utf-8"))
            out_fit = work / "clip_fit.mp4"
            render_clip(
                source_video=src,
                src_info=src_info,
                output_mp4=out_fit,
                output_thumb=work / "clip_fit.jpg",
                start=0.0,
                end=5.0,
                aspect_ratio=AspectRatio.VERTICAL_FIT,
                quality=QualityPreset.FAST,
                ass_path=hi_ass,
                work_dir=work,
                streamer_cam_source=CornerPosition.TOP_RIGHT,
                streamer_cam_target=CornerPosition.BOTTOM_LEFT,
                audio_boost=False,
            )
            self.assertEqual((probe_video(out_fit).width, probe_video(out_fit).height), (720, 1280))

    def test_offline_model_cached(self) -> None:
        self.assertTrue(is_offline_model_cached())

    def test_pip_cam_is_tiny_9_16_ratio(self) -> None:
        pw, ph = _pip_dimensions(720, 1280)
        self.assertAlmostEqual(pw / ph, 9.0 / 16.0, places=2)
        self.assertLessEqual(pw, 170)

        # Adaptive face-fitted Cam Frame matches crop_ar without blurred bars
        apw, aph = _pip_dimensions(720, 1280, crop_ar=0.82)
        self.assertAlmostEqual(apw / aph, 0.82, delta=0.04)
        self.assertLessEqual(apw, 210)
        sqw, sqh = _pip_dimensions(720, 1280, crop_ar=1.0)
        self.assertAlmostEqual(sqw / sqh, 1.0, delta=0.04)

        crop = _cam_source_crop(1280, 720, CornerPosition.TOP_LEFT)
        parts = [int(x) for x in crop.replace("crop=", "").split(":")]
        cw, ch = parts[0], parts[1]
        self.assertAlmostEqual(cw / ch, 9.0 / 16.0, places=2)

    def test_face_tracker_corner_pip_and_main_9_16_expr(self) -> None:
        self.assertTrue(is_face_model_cached())
        # Simulate moving face inside top-left corner + speaker on right side of main frame
        frame_faces = []
        for idx in range(8):
            t = idx * 0.5
            # Corner streamer face around x=180..220, y=50..120 (shifted from naive edge!)
            corner_face = (170.0 + idx * 5.0, 55.0 + idx * 2.0, 62.0, 72.0, 0.92)
            # Main scene speaker on far right side (x=960)
            main_face = (950.0, 180.0, 110.0, 130.0, 0.95)
            frame_faces.append((t, [corner_face, main_face]))

        # When requested explicitly in TOP_LEFT, tracks TOP_LEFT cleanly
        corner_track = track_corner_streamer_face(frame_faces, 1280, 720, CornerPosition.TOP_LEFT)
        self.assertIsNotNone(corner_track)
        self.assertEqual(corner_track.detected_corner, CornerPosition.TOP_LEFT)
        crop_ar = corner_track.cw / corner_track.ch
        self.assertGreaterEqual(crop_ar, 0.56)
        self.assertLessEqual(crop_ar, 0.90)
        pw, ph = _pip_dimensions(720, 1280, crop_ar=crop_ar)
        self.assertAlmostEqual(pw / ph, crop_ar, delta=0.04)
        # Crop center X must track the streamer face near x ~ 200 rather than blind x=93 edge
        mid_kf = corner_track.keyframes[len(corner_track.keyframes) // 2]
        self.assertGreater(mid_kf.x + corner_track.cw / 2.0, 175.0)
        self.assertLess(mid_kf.x + corner_track.cw / 2.0, 245.0)

        main_track = track_main_speaker_9_16(frame_faces, 1280, 720, exclude_corner=CornerPosition.TOP_LEFT)
        self.assertIsNotNone(main_track)
        self.assertGreater(main_track.keyframes[0].x, 700.0)

        expr_x = build_ffmpeg_lerp_expr(corner_track.keyframes, axis="x")
        self.assertIn("if(lt(t,", expr_x)

        # Jump-cut snapping must step instead of gliding smoothly across huge jumps
        snap_expr = build_ffmpeg_lerp_expr(
            [
                corner_track.keyframes[0],
                corner_track.keyframes[-1].__class__(t=2.0, x=980.0, y=500.0),
            ],
            axis="x",
            jump_thresh=80.0,
        )
        self.assertIn("if(lt(t,1.00)", snap_expr)
        self.assertNotIn("*(t-", snap_expr)

        # Cutscene gap > 1.2s splits active intervals so empty cutscene PiP stays hidden
        intervals = _build_active_intervals([0.0, 0.5, 1.0, 5.0, 5.5, 6.0], clip_dur=8.0)
        self.assertEqual(len(intervals), 2)

        # Verify FFmpeg executes dynamic multi-keyframe lerp crop expression cleanly
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            out = work / "tracked.mp4"
            cmd = [
                _ffmpeg_exe(),
                "-v", "error",
                "-y",
                "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=4",
                "-vf", f"crop={corner_track.cw}:{corner_track.ch}:'{expr_x}':20,scale={pw}:{ph}",
                "-c:v", "libx264", "-preset", "ultrafast",
                str(out),
            ]
            subprocess.run(cmd, check=True)
            info = probe_video(out)
            self.assertEqual((info.width, info.height), (pw, ph))

    def test_face_tracker_anywhere_positions_and_anti_npc(self) -> None:
        # 1. Bottom-Center streamer + transient high-conf NPC walking across middle
        frame_faces = []
        for idx in range(10):
            t = idx * 0.4
            bot_center_streamer = (605.0, 560.0, 68.0, 82.0, 0.89)
            faces = [bot_center_streamer]
            if idx in (2, 3, 4):
                # Roaming in-game NPC near center crosshair
                faces.append((540.0 + idx * 38.0, 260.0 + idx * 14.0, 72.0, 86.0, 0.94))
            frame_faces.append((t, faces))

        tr = track_corner_streamer_face(frame_faces, 1280, 720, CornerPosition.AUTO)
        self.assertIsNotNone(tr)
        self.assertEqual(tr.detected_corner, CornerPosition.BOTTOM_CENTER)
        mid = tr.keyframes[len(tr.keyframes) // 2]
        self.assertAlmostEqual(mid.x + tr.cw / 2.0, 639.0, delta=25.0)
        self.assertAlmostEqual(mid.y + tr.ch / 2.0, 601.0, delta=35.0)

        # 2. Mid-Left streamer position
        mid_left_frames = [(idx * 0.5, [(72.0, 315.0 + idx * 2.0, 66.0, 80.0, 0.91)]) for idx in range(6)]
        tr_ml = track_corner_streamer_face(mid_left_frames, 1280, 720, CornerPosition.AUTO)
        self.assertIsNotNone(tr_ml)
        self.assertEqual(tr_ml.detected_corner, CornerPosition.MID_LEFT)

        # 3. Top-Center streamer position
        top_ctr_frames = [(idx * 0.5, [(595.0, 48.0, 74.0, 88.0, 0.92)]) for idx in range(6)]
        tr_tc = track_corner_streamer_face(top_ctr_frames, 1280, 720, CornerPosition.AUTO)
        self.assertIsNotNone(tr_tc)
        self.assertEqual(tr_tc.detected_corner, CornerPosition.TOP_CENTER)

        # 4. Dead-Center streamer position (IRL / full reaction)
        ctr_frames = [(idx * 0.5, [(575.0, 275.0, 125.0, 155.0, 0.94)]) for idx in range(6)]
        tr_c = track_corner_streamer_face(ctr_frames, 1280, 720, CornerPosition.AUTO)
        self.assertIsNotNone(tr_c)
        self.assertEqual(tr_c.detected_corner, CornerPosition.CENTER)
        c_mid = tr_c.keyframes[len(tr_c.keyframes) // 2]
        self.assertAlmostEqual(c_mid.x + tr_c.cw / 2.0, 637.5, delta=25.0)
        self.assertAlmostEqual(c_mid.y + tr_c.ch * 0.45, 352.5, delta=25.0)

    def test_custom_script_and_srt_zero_ai_pacing(self) -> None:
        srt_text = (
            "1\n00:00:00,200 --> 00:00:02,000\nWelcome to World Pixel Map\n\n"
            "2\n00:00:02,200 --> 00:00:04,500\nWatch this quick edit!\n"
        )
        words = parse_custom_script_or_srt(srt_text, duration=6.0)
        self.assertEqual(len(words), 9)
        self.assertGreaterEqual(words[0].start, 0.2)
        self.assertLessEqual(words[-1].end, 4.55)

        plain_words = parse_custom_script_or_srt("नमस्ते दोस्तों आज हम नया रील देखेंगे", duration=5.0, caption_language=CaptionLanguage.HINGLISH)
        self.assertEqual(len(plain_words), 7)
        self.assertEqual(plain_words[1].word.lower(), "doston")


class TestNewFeaturesSuite(unittest.TestCase):
    def test_caption_styles_positions_hook_banner_and_edit_alignment(self) -> None:
        words = [
            WordTimestamp(word="First", start=0.2, end=0.7),
            WordTimestamp(word="second", start=0.8, end=1.4),
            WordTimestamp(word="third", start=4.2, end=4.8),
            WordTimestamp(word="fourth", start=4.9, end=5.5),
        ]
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            ass_boxed = work / "boxed.ass"
            write_highlighted_ass_and_srt(
                words=words,
                ass_path=ass_boxed,
                srt_path=None,
                video_w=720,
                video_h=1280,
                clip_duration=6.0,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                highlight_color=HighlightColor.CYAN,
                caption_style=CaptionStyle.BOXED,
                caption_position=CaptionPosition.TOP,
                caption_scale=1.2,
                hook_banner="WAIT FOR THIS!",
            )
            txt = ass_boxed.read_text(encoding="utf-8")
            self.assertIn("Style: HookBanner", txt)
            self.assertIn("WAIT FOR THIS!", txt)
            self.assertIn(",8,", txt)  # Top alignment

            ass_pop = work / "pop.ass"
            write_highlighted_ass_and_srt(
                words=words,
                ass_path=ass_pop,
                srt_path=None,
                video_w=720,
                video_h=1280,
                clip_duration=6.0,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                highlight_color=HighlightColor.CORAL,
                caption_style=CaptionStyle.POP,
                caption_position=CaptionPosition.CENTER,
            )
            pop_txt = ass_pop.read_text(encoding="utf-8")
            self.assertIn(r"\fscx118\fscy118", pop_txt)
            self.assertIn(",5,", pop_txt)  # Center alignment

        remapped = remap_words_after_jump_cuts(words, [(0.0, 1.6), (4.0, 5.7)])
        self.assertEqual(len(remapped), 4)
        self.assertLess(remapped[2].end, 2.8)  # 2.4s silent gap removed cleanly

        edited_same = align_edited_text_to_words("One two three four", words, clip_duration=6.0)
        self.assertEqual([w.word for w in edited_same], ["One", "two", "three", "four"])
        self.assertEqual(edited_same[0].start, 0.2)

        edited_diff = align_edited_text_to_words("One two", words, clip_duration=6.0)
        self.assertEqual(len(edited_diff), 2)

    def test_silence_jump_cuts_split_screen_music_ducking_and_gpu_probe(self) -> None:
        encoders = detect_available_encoders()
        self.assertIsInstance(encoders, list)

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            src = work / "sil_src.mp4"
            mus = work / "bg.wav"

            # 8s clip with speech at 0..2.5s and 5.2..8s, silent gap in between
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=8",
                    "-f", "lavfi", "-i",
                    "aevalsrc='if(lt(t,2.5)+gt(t,5.2),0.65*sin(2*PI*440*t),0.0)':s=44100:d=8",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(src),
                ],
                check=True,
            )
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "sine=frequency=220:sample_rate=44100:duration=3",
                    str(mus),
                ],
                check=True,
            )

            audio = analyze_audio_signal(src, 8.0)
            ivs, trimmed_ratio = compute_speech_keep_intervals(audio, 0.0, 8.0)
            self.assertGreater(len(ivs), 1)
            self.assertGreater(trimmed_ratio, 0.15)

            out_mp4 = work / "split_jc_mus.mp4"
            out_jpg = work / "split_jc_mus.jpg"
            src_info = probe_video(src)
            enc_used = render_clip(
                source_video=src,
                src_info=src_info,
                output_mp4=out_mp4,
                output_thumb=out_jpg,
                start=0.0,
                end=8.0,
                aspect_ratio=AspectRatio.SPLIT_SCREEN,
                quality=QualityPreset.FAST,
                ass_path=None,
                work_dir=work,
                keep_intervals=ivs,
                encoder_mode=EncoderMode.AUTO,
                bg_music_path=mus,
                music_volume=0.16,
            )
            self.assertTrue(out_mp4.exists())
            self.assertIn(enc_used, {"libx264", "h264_nvenc", "h264_qsv", "h264_amf"})
            out_info = probe_video(out_mp4)
            self.assertEqual((out_info.width, out_info.height), (720, 1280))
            self.assertTrue(out_info.has_audio)
            self.assertLess(out_info.duration, 7.2)

    def test_pipeline_manual_trim_keep_source_update_and_delete(self) -> None:
        import time as _time
        import uuid

        job_id = f"test_{uuid.uuid4().hex[:6]}"
        job_dir = OUTPUT_DIR / job_id
        work_dir = job_dir / "_work"
        work_dir.mkdir(parents=True, exist_ok=True)
        local_src = work_dir / "local_source.mp4"
        try:
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=7",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=7",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(local_src),
                ],
                check=True,
            )
            req = ClipRequest(
                url="https://example.com/local",
                num_clips=1,
                highlighted_captions=False,
                aspect_ratio=AspectRatio.VERTICAL_FIT,
                caption_style=CaptionStyle.BOXED,
                caption_position=CaptionPosition.CENTER,
                manual_start=1.0,
                manual_end=5.0,
                hook_banner="TEST HOOK",
                keep_source=True,
                use_source_cache=False,
                encoder_mode=EncoderMode.CPU,
            )
            job_manager.submit_local_file_job(job_id=job_id, video_path=local_src, title="SynthTest", req=req)
            deadline = _time.time() + 45.0
            final = None
            while _time.time() < deadline:
                cur = job_manager.get_job(job_id)
                if cur and cur.status in {"completed", "failed", "cancelled"}:
                    final = cur
                    break
                _time.sleep(0.25)

            self.assertIsNotNone(final)
            self.assertEqual(final.status, "completed", msg=str(final.error))
            self.assertTrue(final.source_kept)
            self.assertTrue((job_dir / "source.mp4").exists())
            self.assertEqual(len(final.clips), 1)
            self.assertEqual(final.clips[0].start, 1.0)
            self.assertEqual(final.clips[0].end, 5.0)

            # Single-clip trim & caption re-burn update
            updated = job_manager.update_clip(
                job_id=job_id,
                rank=1,
                patch=ClipUpdateRequest(start=1.5, end=4.5, caption_text="Custom edited line"),
            )
            self.assertEqual(updated.start, 1.5)
            self.assertEqual(updated.end, 4.5)
            self.assertEqual(updated.caption_source, "edited_manual")
            self.assertEqual([w.word for w in updated.words], ["Custom", "edited", "line"])

            # API helper checks
            h = health_check()
            self.assertIn("available_gpu_encoders", h)
            self.assertIn("ollama", h)
            self.assertIsInstance(list_active_queue(), list)
            self.assertIsInstance(get_ollama_status(), dict)
            self.assertIsInstance(wipe_source_cache(), dict)
        finally:
            res = delete_job_output(job_id)
            self.assertTrue(res["deleted"])
            self.assertFalse(job_dir.exists())

    def test_manual_range_multi_clip_pipeline(self) -> None:
        import time as _time
        job_id = "test_manual_range_multi"
        try:
            with tempfile.TemporaryDirectory() as tmp:
                local_src = Path(tmp) / "input_range.mp4"
                subprocess.run(
                    [
                        _ffmpeg_exe(),
                        "-y",
                        "-v",
                        "error",
                        "-f",
                        "lavfi",
                        "-i",
                        "testsrc=size=640x360:rate=24:duration=40",
                        "-f",
                        "lavfi",
                        "-i",
                        "sine=frequency=440:sample_rate=44100:duration=40",
                        "-c:v",
                        "libx264",
                        "-preset",
                        "ultrafast",
                        "-pix_fmt",
                        "yuv420p",
                        "-c:a",
                        "aac",
                        str(local_src),
                    ],
                    check=True,
                )
                req = ClipRequest(
                    url="https://example.com/local",
                    num_clips=3,
                    clip_duration=10,
                    highlighted_captions=False,
                    aspect_ratio=AspectRatio.VERTICAL_FIT,
                    caption_style=CaptionStyle.CLASSIC,
                    caption_position=CaptionPosition.BOTTOM,
                    manual_start=5.0,
                    manual_end=38.0,
                    keep_source=False,
                    use_source_cache=False,
                    encoder_mode=EncoderMode.CPU,
                )
                job_manager.submit_local_file_job(job_id=job_id, video_path=local_src, title="RangeTest", req=req)
                deadline = _time.time() + 45.0
                final = None
                while _time.time() < deadline:
                    cur = job_manager.get_job(job_id)
                    if cur and cur.status in {"completed", "failed", "cancelled"}:
                        final = cur
                        break
                    _time.sleep(0.25)

                self.assertIsNotNone(final)
                self.assertEqual(final.status, "completed", msg=str(final.error))
                self.assertEqual(len(final.clips), 3)
                for clip in final.clips:
                    self.assertGreaterEqual(clip.start, 5.0)
                    self.assertLessEqual(clip.end, 38.0)
        finally:
            if (OUTPUT_DIR / job_id).exists():
                delete_job_output(job_id)

    def test_ollama_safe_fallback_and_cancel_job(self) -> None:
        # Unreachable or non-existent model always degrades cleanly without raising
        self.assertEqual(score_topic_relevance("", "topic", [{"preview": "hello"}]), {})
        self.assertIsNone(enhance_social_hook_with_ollama("", "some clip text here", "Title", "YouTube"))
        st = get_ollama_status()
        self.assertIn("available", st)
        self.assertIn("models", st)
        lai = get_local_ai_status()
        self.assertIn("ollama", lai)
        self.assertIn("lmstudio", lai)

        # Provider parsing & display label helpers
        self.assertEqual(parse_provider_and_model("lmstudio::qwen2.5-7b-instruct", "auto"), ("lmstudio", "qwen2.5-7b-instruct"))
        self.assertEqual(parse_provider_and_model("ollama::llama3.2", "auto"), ("ollama", "llama3.2"))
        self.assertEqual(format_ai_label("lmstudio::qwen2.5-7b-instruct"), "LM Studio (qwen2.5-7b-instruct)")

        # Mock local LM Studio OpenAI-compatible server on localhost
        from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
        import threading as _threading
        from unittest.mock import patch

        class _LMHandler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                return

            def do_GET(self):
                if self.path == "/v1/models":
                    body = json.dumps({"object": "list", "data": [{"id": "qwen2.5-7b-instruct"}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

            def do_POST(self):
                length = int(self.headers.get("Content-Length") or 0)
                raw_req = self.rfile.read(length).decode("utf-8")
                if self.path == "/v1/chat/completions":
                    if "scores" in raw_req:
                        content = '```json\n{"scores": {"0": 0.92, "1": 0.25}}\n```'
                    else:
                        content = '{"title": "Stop Making This Pricing Mistake!", "hook_caption": "Most founders miss this rule."}'
                    body = json.dumps({"choices": [{"message": {"content": content}}]}).encode("utf-8")
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(body)))
                    self.end_headers()
                    self.wfile.write(body)

        srv = ThreadingHTTPServer(("127.0.0.1", 0), _LMHandler)
        port = srv.server_address[1]
        t = _threading.Thread(target=srv.serve_forever, daemon=True)
        t.start()
        try:
            with patch("app.ollama_service.LMSTUDIO_BASE_URL", f"http://127.0.0.1:{port}"):
                lm_stat = check_lmstudio_status(base_url=f"http://127.0.0.1:{port}")
                self.assertTrue(lm_stat["available"])
                self.assertEqual(lm_stat["models"], ["qwen2.5-7b-instruct"])

                scores = score_topic_relevance(
                    "lmstudio::qwen2.5-7b-instruct",
                    "pricing",
                    [{"preview": "Pricing strategy mistake"}, {"preview": "Random intro"}],
                )
                self.assertAlmostEqual(scores[0], 0.92, places=2)
                polished = enhance_social_hook_with_ollama(
                    "lmstudio::qwen2.5-7b-instruct",
                    "Never underprice your product when launching.",
                    "SaaS Pricing Guide",
                    "YouTube",
                )
                self.assertIsNotNone(polished)
                self.assertEqual(polished["title"], "Stop Making This Pricing Mistake!")
        finally:
            srv.shutdown()
            srv.server_close()

        # Verify cancelling a job marks it cancelled cleanly without touching live network or stalling queue
        import time as _time

        dl_entered = _threading.Event()

        def _blocked_download(url, work_dir, cancel_event=None, **kwargs):
            dl_entered.set()
            for _ in range(50):
                if cancel_event and cancel_event.is_set():
                    raise RuntimeError("Job cancelled by user.")
                _time.sleep(0.05)
            raise RuntimeError("Job cancelled by user.")

        with patch("app.pipeline.download_video_and_captions", side_effect=_blocked_download):
            job = job_manager.submit_job(ClipRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ"), platform="YouTube")
            dl_entered.wait(timeout=3.0)
            cancelled = job_manager.cancel_job(job.job_id)
            self.assertIsNotNone(cancelled)
            self.assertIn(cancelled.status, {"cancelled", "running"})
            # Wait for the cancelled worker task to finish before deleting & moving to next test
            deadline = _time.time() + 5.0
            while _time.time() < deadline:
                cur = job_manager.get_job(job.job_id)
                if cur and cur.status == "cancelled":
                    break
                _time.sleep(0.05)
            cur = job_manager.get_job(job.job_id)
            self.assertIsNotNone(cur)
            self.assertEqual(cur.status, "cancelled")
            job_manager.delete_job(job.job_id)

    def test_caption_language_strictness_hinglish_nukta_and_split_cam_placement(self) -> None:
        # 1. _select_caption_languages never falls back to wrong languages
        info_only_en = {"language": "en", "subtitles": {"en": [{}]}, "automatic_captions": {"en": [{}]}}
        self.assertEqual(_select_caption_languages(info_only_en, CaptionLanguage.HINDI), [])
        self.assertEqual(_select_caption_languages(info_only_en, CaptionLanguage.HINGLISH), [])
        self.assertIn("en", _select_caption_languages(info_only_en, CaptionLanguage.ENGLISH))

        info_mixed = {
            "language": "hi",
            "subtitles": {},
            "automatic_captions": {"en-IN": [{}], "hi": [{}], "hi-orig": [{}], "es": [{}]},
        }
        self.assertEqual(_select_caption_languages(info_mixed, CaptionLanguage.HINDI)[0], "hi")
        self.assertNotIn("en-IN", _select_caption_languages(info_mixed, CaptionLanguage.HINDI))
        # Hinglish prefers hi before en-IN so Hindi videos don't become plain English
        self.assertEqual(_select_caption_languages(info_mixed, CaptionLanguage.HINGLISH)[0], "hi")
        self.assertNotIn("en-IN", _select_caption_languages(info_mixed, CaptionLanguage.HINGLISH))

        # 2. Script mismatch detector + nukta Hinglish transliterator
        en_words = [WordTimestamp(word="Hello", start=0.0, end=0.5), WordTimestamp(word="everyone", start=0.5, end=1.0)]
        hi_words = [WordTimestamp(word="नमस्ते", start=0.0, end=0.5), WordTimestamp(word="दोस्तों", start=0.5, end=1.0)]
        self.assertFalse(_words_match_requested_language(en_words, CaptionLanguage.HINDI))
        self.assertTrue(_words_match_requested_language(hi_words, CaptionLanguage.HINDI))
        self.assertFalse(_words_match_requested_language(hi_words, CaptionLanguage.ENGLISH))
        self.assertTrue(_words_match_requested_language(en_words, CaptionLanguage.ENGLISH))

        hinglish_out = devanagari_to_hinglish("यह सबसे बड़ी गलती है और मज़ा आया")
        self.assertEqual(hinglish_out, "yeh sabse badi galti hai aur maza aaya")

        # 3. Split 50/50 placement: top half vs bottom half (even with cam_source=OFF fallback crop)
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            src = work / "split_pos_src.mp4"
            # Upper half bright red, lower half solid blue -> verify top vs bottom panel swap!
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "color=c=red:s=640x360:d=2",
                    "-f", "lavfi", "-i", "color=c=blue:s=640x360:d=2",
                    "-filter_complex", "[0:v][1:v]vstack=inputs=2[v]",
                    "-map", "[v]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    str(src),
                ],
                check=True,
            )
            src_info = probe_video(src)
            out_top = work / "split_top.mp4"
            out_bot = work / "split_bot.mp4"
            render_clip(
                source_video=src, src_info=src_info, output_mp4=out_top, output_thumb=work / "t1.jpg",
                start=0.0, end=2.0, aspect_ratio=AspectRatio.SPLIT_SCREEN, quality=QualityPreset.FAST,
                ass_path=None, work_dir=work, split_cam_position=SplitCamPosition.TOP,
            )
            render_clip(
                source_video=src, src_info=src_info, output_mp4=out_bot, output_thumb=work / "t2.jpg",
                start=0.0, end=2.0, aspect_ratio=AspectRatio.SPLIT_SCREEN, quality=QualityPreset.FAST,
                ass_path=None, work_dir=work, split_cam_position=SplitCamPosition.BOTTOM,
            )
            import cv2
            c_top = cv2.VideoCapture(str(out_top))
            _, f_top = c_top.read()
            c_top.release()
            c_bot = cv2.VideoCapture(str(out_bot))
            _, f_bot = c_bot.read()
            c_bot.release()
            # In out_top, upper half crops top of source (pure red -> R >> B); in out_bot, lower half has cam (pure red -> R >> B)
            self.assertGreater(int(f_top[200, 360, 2]), int(f_top[200, 360, 0]) + 100)
            self.assertGreater(int(f_bot[1050, 360, 2]), int(f_bot[1050, 360, 0]) + 100)

    def test_improved_moment_detection_and_auto_best_hooks(self) -> None:
        # 1. Best Hook Banner generation (strips music noise/fillers, distinct per clip, English/Hindi/Hinglish)
        used: set[str] = set()
        m1 = MomentCandidate(rank=1, start=12.0, end=42.0, duration=30.0, score=94.0, reasons=["Strong Opening Hook"])
        m2 = MomentCandidate(rank=2, start=50.0, end=80.0, duration=30.0, score=88.0, reasons=["High Vocal Energy"])
        m3 = MomentCandidate(rank=3, start=90.0, end=120.0, duration=30.0, score=83.0, reasons=["Top Dynamic Moment"])

        h1 = generate_best_hook_banner(
            clip_text="[♪♪♪] Yeah so um, why do 90% of creators miss this step? Let me break it down.",
            video_title="Creator Growth Guide",
            moment=m1,
            caption_language=CaptionLanguage.ENGLISH,
            used_hooks=used,
        )
        self.assertIn("90%", h1)
        self.assertNotIn("♪", h1)
        self.assertLessEqual(len(h1), 48)

        # Identical music/empty text for clips 2 and 3 must still produce unique non-empty hooks
        h2 = generate_best_hook_banner(
            clip_text="[♪♪♪] ♪",
            video_title="Pro Valorant Clutch",
            moment=m2,
            video_tags=["Valorant", "Gaming"],
            caption_language=CaptionLanguage.ENGLISH,
            used_hooks=used,
        )
        h3 = generate_best_hook_banner(
            clip_text="",
            video_title="Pro Valorant Clutch",
            moment=m3,
            video_tags=["Valorant", "Gaming"],
            caption_language=CaptionLanguage.ENGLISH,
            used_hooks=used,
        )
        self.assertTrue(h2 and h3)
        self.assertNotEqual(h1.lower(), h2.lower())
        self.assertNotEqual(h2.lower(), h3.lower())

        # Hindi & Hinglish hooks + clean social title without musical notes
        h_hi = generate_best_hook_banner(
            clip_text="ये गलती कभी मत करना! असली सच सुनिए।",
            video_title="Hindi Tips",
            moment=m1,
            caption_language=CaptionLanguage.HINDI,
        )
        self.assertIn("गलती", h_hi)

        h_hing = generate_best_hook_banner(
            clip_text="यह सबसे बड़ी गलती है! आखिर तक देखो।",
            video_title="Hinglish Tips",
            moment=m1,
            caption_language=CaptionLanguage.HINGLISH,
        )
        self.assertIn("GALTI", h_hing)

        clean_social = suggest_social_metadata(
            clip_text="[♪♪♪] ♪ Why nobody talks about this secret? ♪ We're learning fast.",
            video_title="Music Tutorial",
            channel="WPM",
            platform="YouTube",
            moment=m1,
        )
        self.assertNotIn("♪", clean_social.title)
        self.assertIn("?", clean_social.title)

        # Long unpunctuated sentence still condenses into a crisp clip-specific hook banner
        h_long = generate_best_hook_banner(
            clip_text="Here is why nobody talks about this big secret in modern editing workflows today",
            video_title="Editing Tips",
            moment=m1,
        )
        self.assertIn("SECRET", h_long)
        self.assertLessEqual(len(h_long), 46)

        # 2. Moment detector skips leading sub-bass / [Music] intro & snaps intra-segment word boundaries
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            src = work / "intro_skip.mp4"
            # 0..11s: low 80Hz bass rumble; 11..22s: 650Hz speech-band burst; 22..32s: quiet 120Hz hum
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=32",
                    "-f", "lavfi", "-i",
                    "aevalsrc='if(lt(t,11),0.65*sin(2*PI*80*t),if(lt(t,22),0.75*sin(2*PI*650*t),0.12*sin(2*PI*120*t)))':s=44100:d=32",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(src),
                ],
                check=True,
            )
            segs = [
                TranscriptSegment(text="[♪♪♪] [Music]", start=0.0, end=10.5),
                TranscriptSegment(
                    text="Intro ended. Here's why 95% of channels fail early! Always hook viewers first.",
                    start=11.0,
                    end=21.8,
                    has_word_timing=True,
                    words=[
                        WordTimestamp(word="Intro", start=11.0, end=11.4),
                        WordTimestamp(word="ended.", start=11.4, end=11.9),
                        WordTimestamp(word="Here's", start=12.1, end=12.5),
                        WordTimestamp(word="why", start=12.5, end=12.8),
                        WordTimestamp(word="95%", start=12.8, end=13.3),
                        WordTimestamp(word="of", start=13.3, end=13.5),
                        WordTimestamp(word="channels", start=13.5, end=14.1),
                        WordTimestamp(word="fail", start=14.1, end=14.5),
                        WordTimestamp(word="early!", start=14.5, end=15.0),
                    ],
                ),
                TranscriptSegment(text="Subscribe for part two later.", start=23.0, end=30.0),
            ]
            moments, audio = detect_best_moments(
                video_path=src,
                duration=32.0,
                num_clips=2,
                target_duration=10,
                segments=segs,
            )
            self.assertEqual(len(moments), 2)
            self.assertGreaterEqual(moments[0].start, 9.5)
            self.assertLessEqual(moments[0].start, 14.0)
            self.assertIsNotNone(audio.speech_band_10hz)
            self.assertGreater(float(audio.speech_band_10hz[150]), float(audio.speech_band_10hz[40]))
            pauses = _find_pause_points(audio, segs, 32.0)
            self.assertTrue(any(abs(p - 12.0) < 0.25 for p in pauses))

        # 3. End-to-end prepended video hook + banner on multi-clip local job + update_clip preservation
        import time as _time
        import uuid

        job_id = f"hook_{uuid.uuid4().hex[:6]}"
        job_dir = OUTPUT_DIR / job_id
        work_dir = job_dir / "_work"
        work_dir.mkdir(parents=True, exist_ok=True)
        local_src = work_dir / "local_source.mp4"
        try:
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=1280x720:rate=24:duration=28",
                    "-f", "lavfi", "-i",
                    "aevalsrc='if(between(t,7,11)+between(t,20,24),0.85*sin(2*PI*600*t),0.35*sin(2*PI*420*t))':s=44100:d=28",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(local_src),
                ],
                check=True,
            )
            req = ClipRequest(
                url="https://example.com/local",
                num_clips=2,
                clip_duration=12,
                highlighted_captions=False,
                auto_hook=True,
                hook_banner="",
                keep_source=True,
                use_source_cache=False,
                encoder_mode=EncoderMode.CPU,
            )
            job_manager.submit_local_file_job(job_id=job_id, video_path=local_src, title="Viral Gaming Test", req=req)
            deadline = _time.time() + 60.0
            final = None
            while _time.time() < deadline:
                cur = job_manager.get_job(job_id)
                if cur and cur.status in {"completed", "failed", "cancelled"}:
                    final = cur
                    break
                _time.sleep(0.25)

            self.assertIsNotNone(final)
            self.assertEqual(final.status, "completed", msg=str(final.error))
            self.assertEqual(len(final.clips), 2)
            self.assertTrue(final.clips[0].hook_banner)
            self.assertTrue(final.clips[1].hook_banner)
            self.assertNotEqual(final.clips[0].hook_banner.lower(), final.clips[1].hook_banner.lower())
            # Verify a tiny video+audio hook clip was physically prepended before each generated clip
            self.assertIsNotNone(final.clips[0].hook_start)
            self.assertIsNotNone(final.clips[0].hook_end)
            self.assertIsNotNone(final.clips[1].hook_start)
            self.assertIsNotNone(final.clips[1].hook_end)
            c1_info = probe_video(job_dir / final.clips[0].filename)
            self.assertGreater(c1_info.duration, (final.clips[0].end - final.clips[0].start) + 1.2)

            # Updating hook_banner alone preserves prepended video hook; trimming preserves auto hook_banner
            orig_hook = final.clips[0].hook_banner
            kept_vid_hook = job_manager.update_clip(
                job_id=job_id,
                rank=1,
                patch=ClipUpdateRequest(hook_banner="CUSTOM EDITED HOOK!"),
            )
            self.assertEqual(kept_vid_hook.hook_banner, "CUSTOM EDITED HOOK!")
            self.assertEqual(kept_vid_hook.hook_start, final.clips[0].hook_start)

            trimmed = job_manager.update_clip(
                job_id=job_id,
                rank=1,
                patch=ClipUpdateRequest(start=final.clips[0].start, end=min(28.0, final.clips[0].start + 6.0)),
            )
            self.assertEqual(trimmed.hook_banner, "CUSTOM EDITED HOOK!")
            self.assertTrue(orig_hook)
        finally:
            delete_job_output(job_id)

        # 4. Local AI general viral scoring (empty topic) + hook_banner extraction check
        self.assertEqual(score_moments_with_local_ai("", [{"preview": "hello"}]), {})

    def test_hindi_captions_translation_and_upload_kit(self) -> None:
        from unittest.mock import patch

        # 1. Split Devanagari combining matra tokens merge cleanly onto base word
        merged = _merge_indic_word_tokens(
            [
                WordTimestamp(word="नमस", start=0.0, end=0.2),
                WordTimestamp(word="्ते", start=0.2, end=0.4),
                WordTimestamp(word="दोस", start=0.4, end=0.6),
                WordTimestamp(word="्तों!", start=0.6, end=0.9),
            ]
        )
        self.assertEqual([w.word for w in merged], ["नमस्ते", "दोस्तों!"])

        # 2. English YouTube segments cleanly translate to Hindi captions when CaptionLanguage.HINDI is picked
        en_segs = [
            TranscriptSegment(
                text="Why do 90% of players miss this secret?",
                start=0.5,
                end=4.0,
                has_word_timing=True,
                words=[
                    WordTimestamp(word="Why", start=0.5, end=0.9),
                    WordTimestamp(word="do", start=0.9, end=1.2),
                    WordTimestamp(word="90%", start=1.2, end=1.8),
                    WordTimestamp(word="of", start=1.8, end=2.0),
                    WordTimestamp(word="players", start=2.0, end=2.6),
                    WordTimestamp(word="miss", start=2.6, end=3.1),
                    WordTimestamp(word="this", start=3.1, end=3.5),
                    WordTimestamp(word="secret?", start=3.5, end=4.0),
                ],
            )
        ]
        with patch("app.caption_engine.translate_phrases_to_hindi", return_value=["90% खिलाड़ी यह राज़ क्यों चूक जाते हैं?"]):
            hi_words, cap_src, ai_flag = get_clip_words(
                video_path=Path("unused.mp4"),
                segments=en_segs,
                clip_start=0.0,
                clip_end=5.0,
                audio=None,
                mode=CaptionEngineMode.AUTO,
                work_dir=Path("."),
                rank=1,
                caption_language=CaptionLanguage.HINDI,
            )
        self.assertFalse(ai_flag)
        self.assertEqual(cap_src, "youtube_word_sync")
        self.assertTrue(_words_match_requested_language(hi_words, CaptionLanguage.HINDI))

        # 3. Hindi Upload Copy Kit preserves Devanagari keywords/hashtags and renders Hindi CTA
        moment = MomentCandidate(rank=1, start=0.0, end=15.0, duration=15.0, score=93.0, reasons=["Strong Opening Hook"])
        social = suggest_social_metadata(
            clip_text="90% खिलाड़ी यह बड़ी गलती क्यों करते हैं? असली तरीका आज सीखें।",
            video_title="गेमिंग गाइड हिंदी",
            channel="WPM Gaming",
            platform="YouTube",
            moment=moment,
            video_tags=["गेमिंग", "टिप्स"],
            caption_language=CaptionLanguage.HINDI,
        )
        self.assertIn("गलती", social.title)
        self.assertIn("#गेमिंग", social.hashtags)
        self.assertIn("#Hindi", social.hashtags)
        self.assertIn("कमेंट में अपनी राय", social.facebook_caption)
        self.assertIn("Clipped with: Local ClipCraft by WPM", social.youtube_caption)
        self.assertIn("https://github.com/WorldPixelMap/ClipCraft-by-WPM", social.youtube_caption)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.youtube_caption)
        self.assertIn("Developer Credit:\nHMJSarkar: https://www.instagram.com/hmjsarkar", social.facebook_caption)

    def test_subtitle_429_does_not_abort_video_download(self) -> None:
        from unittest.mock import patch

        class _MockYDL:
            def __init__(self, opts):
                self.params = dict(opts)
                self._progress_hooks = list(opts.get("progress_hooks") or [])

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=False):
                return {
                    "id": "vid429",
                    "title": "Hindi Rate Limit Test",
                    "uploader": "WPM",
                    "duration": 30.0,
                    "language": "en",
                    "subtitles": {},
                    "automatic_captions": {
                        "hi": [{"ext": "json3", "url": "https://example.com/timedtext_hi"}],
                        "en": [{"ext": "json3", "url": "https://example.com/timedtext_en"}],
                    },
                }

            def process_ie_result(self, info, download=True):
                # Must not require subtitles during video pass
                assert not self.params.get("writesubtitles")
                assert not self.params.get("writeautomaticsub")
                outtmpl = self.params["outtmpl"]
                Path(outtmpl.replace("%(ext)s", "mp4")).write_bytes(b"fake_mp4_bytes")
                return info

            def process_subtitles(self, video_id, manual, auto):
                lang = (self.params.get("subtitleslangs") or ["en"])[0]
                return {lang: {"ext": "json3", "url": f"https://example.com/timedtext_{lang}"}}

            def dl(self, dest, sub_info, subtitle=False):
                if "_hi" in sub_info["url"]:
                    raise RuntimeError("HTTP Error 429: Too Many Requests")
                Path(dest).write_text(
                    json.dumps({"events": [{"tStartMs": 500, "dDurationMs": 2000, "segs": [{"utf8": "Watch this!"}]}]}),
                    encoding="utf-8",
                )

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            with patch("app.youtube_service.yt_dlp.YoutubeDL", _MockYDL), patch("app.youtube_service.time.sleep"):
                vpath, segs, _, insp = download_video_and_captions(
                    "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
                    work_dir=work,
                    preferred_language=CaptionLanguage.HINDI,
                )
            self.assertTrue(vpath.exists())
            self.assertEqual(len(segs), 1)
            self.assertEqual(segs[0].text, "Watch this!")
            self.assertEqual(insp.video_id, "vid429")

    def test_live_stream_url_validation_multiplatform(self) -> None:
        cases = [
            ("https://www.youtube.com/@MrBeast/live", "https://www.youtube.com/@MrBeast/live", "YouTube"),
            ("https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA/live", "https://www.youtube.com/channel/UCX6OQ3DkcsbYNE6H8uQQuVA/live", "YouTube"),
            ("https://www.youtube.com/c/WorldPixelMap/live", "https://www.youtube.com/c/WorldPixelMap/live", "YouTube"),
            ("https://www.youtube.com/user/testuser/live", "https://www.youtube.com/user/testuser/live", "YouTube"),
            ("https://www.youtube.com/live/jfKfPfyJRdk", "https://www.youtube.com/watch?v=jfKfPfyJRdk", "YouTube"),
            ("https://www.twitch.tv/shroud", "https://www.twitch.tv/shroud", "Twitch"),
            ("https://kick.com/xqc", "https://kick.com/xqc", "Kick"),
            ("https://www.tiktok.com/@creator/live", "https://www.tiktok.com/@creator/live", "TikTok"),
            ("https://www.facebook.com/gaming/live", "https://www.facebook.com/gaming/live", "Facebook"),
            ("https://chzzk.naver.com/live/abc123", "https://chzzk.naver.com/live/abc123", "CHZZK"),
            ("https://play.sooplive.co.kr/streamer", "https://play.sooplive.co.kr/streamer", "SOOP"),
            ("https://live.bilibili.com/123456", "https://live.bilibili.com/123456", "Bilibili"),
            ("https://www.douyu.com/99999", "https://www.douyu.com/99999", "Douyu"),
            ("https://www.huya.com/streamer", "https://www.huya.com/streamer", "Huya"),
            ("https://dlive.tv/streamer", "https://dlive.tv/streamer", "DLive"),
            ("https://live.vkvideo.ru/streamer", "https://live.vkvideo.ru/streamer", "VK Video Live"),
            ("https://live.nicovideo.jp/watch/lv123", "https://live.nicovideo.jp/watch/lv123", "Niconico"),
            ("https://17.live/en/live/12345", "https://17.live/en/live/12345", "17LIVE"),
            ("https://trovo.live/s/streamer", "https://trovo.live/s/streamer", "Trovo"),
            ("https://cdn.example.com/live/master.m3u8", "https://cdn.example.com/live/master.m3u8", "Direct Stream"),
            ("rtmp://live.example.com/app/streamkey", "rtmp://live.example.com/app/streamkey", "Direct Stream"),
            ("rtsp://cam.example.com/live.sdp", "rtsp://cam.example.com/live.sdp", "Direct Stream"),
        ]
        for raw, expected_url, expected_plat in cases:
            got_url, got_plat = validate_video_url(raw)
            self.assertEqual((got_url, got_plat), (expected_url, expected_plat))

        self.assertEqual(
            validate_youtube_url("https://www.youtube.com/@MrBeast/live"),
            "https://www.youtube.com/@MrBeast/live",
        )
        with self.assertRaises(ValueError):
            validate_video_url("rtmp://127.0.0.1/live/secret")
        with self.assertRaises(ValueError):
            validate_video_url("https://localhost/live/master.m3u8")

    def test_live_stream_inspection_and_dvr_fallback(self) -> None:
        from unittest.mock import patch

        live_info = {
            "id": "live123",
            "title": "24/7 LoFi Live",
            "uploader": "StreamHost",
            "is_live": True,
            "live_status": "is_live",
            "duration": None,
            "extractor_key": "TwitchStream",
            "formats": [{"format_id": "1080p", "is_from_start": True}],
        }
        insp = _build_inspection_from_info(live_info, "Streaming Video", CaptionLanguage.AUTO)
        self.assertTrue(insp.is_live)
        self.assertEqual(insp.live_status, "is_live")
        self.assertTrue(insp.supports_dvr_from_start)
        self.assertEqual(insp.platform, "TwitchStream")

        with self.assertRaises(ValueError):
            _build_inspection_from_info({"id": "up1", "live_status": "is_upcoming"}, "YouTube", CaptionLanguage.AUTO)

        with patch("app.main.inspect_video", return_value=insp):
            resp = inspect_source_video(InspectRequest(url="https://www.twitch.tv/streamhost"))
            self.assertTrue(resp.is_live)
            self.assertTrue(resp.supports_dvr_from_start)
            self.assertEqual(resp.recommended_max_clips, MAX_CLIPS_PER_JOB)

        # Fallback from DVR (--live-from-start) to live edge when platform lacks DVR formats
        seen_from_start: list[bool] = []

        class _FallbackYDL:
            def __init__(self, opts):
                self.params = dict(opts)
                self.cookiejar = None

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

            def extract_info(self, url, download=False):
                flag = bool(self.params.get("live_from_start"))
                seen_from_start.append(flag)
                if flag:
                    raise RuntimeError("--live-from-start is passed, but there are no formats that can be downloaded from the start.")
                return {
                    "id": "kicklive1",
                    "title": "Kick Live Stream",
                    "uploader": "KickHost",
                    "is_live": True,
                    "live_status": "is_live",
                    "url": "https://cdn.example.com/kick.m3u8",
                    "protocol": "m3u8_native",
                }

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            fake_mp4 = work / "source.mp4"
            fake_mp4.write_bytes(b"captured")
            with (
                patch("app.youtube_service.yt_dlp.YoutubeDL", _FallbackYDL),
                patch("app.youtube_service._capture_live_stream_ffmpeg", return_value=fake_mp4) as cap_mock,
            ):
                vpath, segs, _, out_insp = download_video_and_captions(
                    "https://kick.com/kickhost",
                    work_dir=work,
                    live_capture_seconds=60,
                    live_from_start=True,
                )
            self.assertEqual(seen_from_start, [True, False])
            self.assertEqual(vpath, fake_mp4)
            self.assertEqual(segs, [])
            self.assertTrue(out_insp.is_live)
            self.assertEqual(cap_mock.call_args.kwargs["capture_seconds"], 60)

    def test_ffmpeg_live_capture_and_dvr_fragment_wrapper(self) -> None:
        import threading

        # 1. Verify _wrap_dvr_fragments_for_capture bounds callable YouTube DVR generators
        def _gen(ctx):
            i = 0
            while True:
                yield {"url": f"https://example.com/seg?sq={i}"}
                i += 1

        dvr_info = {
            "formats": [{"format_id": "v1", "target_duration": 5.0, "fragments": _gen}],
            "requested_formats": [{"format_id": "v1", "target_duration": 5.0, "fragments": _gen}],
        }
        self.assertTrue(_wrap_dvr_fragments_for_capture(dvr_info, capture_seconds=12))
        items = list(dvr_info["formats"][0]["fragments"]({}))
        self.assertEqual(len(items), 4)  # ceil(12/5) + 1 = 4

        # 2. Integration test with FFmpeg reading a live-style TS stream with non-zero PTS
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            ts_src = work / "live_feed.ts"
            subprocess.run(
                [
                    _ffmpeg_exe(),
                    "-y",
                    "-f", "lavfi", "-i", "testsrc=size=320x240:rate=24",
                    "-f", "lavfi", "-i", "sine=frequency=520",
                    "-t", "10",
                    "-output_ts_offset", "7200",
                    "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac",
                    str(ts_src),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )
            progress_events: list[tuple[int, str]] = []
            cap_dir = work / "cap"
            cap_dir.mkdir(parents=True, exist_ok=True)
            captured = _capture_live_stream_ffmpeg(
                selected_formats=[{"url": str(ts_src), "protocol": "file"}],
                info={"id": "ts1"},
                work_dir=cap_dir,
                platform="Twitch",
                capture_seconds=4,
                progress_cb=lambda pct, msg: progress_events.append((pct, msg)),
            )
            self.assertTrue(captured.exists())
            info = probe_video(captured)
            self.assertGreaterEqual(info.duration, 3.2)
            self.assertLessEqual(info.duration, 5.2)
            self.assertTrue(any("Capturing Twitch live stream" in msg for _, msg in progress_events))

            # Cancellation must abort immediately
            cancel_ev = threading.Event()
            cancel_ev.set()
            cap_cancel_dir = work / "cap_cancel"
            cap_cancel_dir.mkdir(parents=True, exist_ok=True)
            with self.assertRaisesRegex(RuntimeError, "cancelled"):
                _capture_live_stream_ffmpeg(
                    selected_formats=[{"url": str(ts_src), "protocol": "file"}],
                    info={"id": "ts1"},
                    work_dir=cap_cancel_dir,
                    platform="Kick",
                    capture_seconds=10,
                    cancel_event=cancel_ev,
                )

    def test_live_stream_pipeline_end_to_end(self) -> None:
        import time
        from unittest.mock import patch
        from app.pipeline import _load_cached_source

        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            live_src = work / "captured_live.mp4"
            subprocess.run(
                [
                    _ffmpeg_exe(),
                    "-y",
                    "-f", "lavfi", "-i", "testsrc=size=640x360:rate=25",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100",
                    "-t", "12",
                    "-c:v", "libx264", "-preset", "ultrafast",
                    "-c:a", "aac",
                    str(live_src),
                ],
                check=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
            )

            live_insp = VideoInspection(
                video_id="twitch_live_1",
                platform="Twitch",
                title="Live Clutch Stream",
                channel="ProStreamer",
                duration=0.0,
                thumbnail=None,
                heatmap=[],
                caption_languages=[],
                source_url="https://www.twitch.tv/prostreamer",
                is_live=True,
                live_status="is_live",
                supports_dvr_from_start=False,
            )

            def _fake_download(url, work_dir, **kwargs):
                if kwargs.get("inspection_cb"):
                    kwargs["inspection_cb"](live_insp)
                dest = work_dir / "source.mp4"
                dest.write_bytes(live_src.read_bytes())
                return dest, [], {"is_live": True}, live_insp

            req = ClipRequest(
                url="https://www.twitch.tv/prostreamer",
                num_clips=1,
                clip_duration=10,
                live_capture_seconds=30,
                highlighted_captions=False,
                auto_hook=False,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                encoder_mode=EncoderMode.CPU,
                use_source_cache=True,
            )
            with patch("app.pipeline.download_video_and_captions", side_effect=_fake_download):
                job = job_manager.submit_job(req, platform="Twitch")
                job_id = job.job_id
                try:
                    deadline = time.time() + 30.0
                    final = job
                    while time.time() < deadline:
                        cur = job_manager.get_job(job_id)
                        if cur and cur.status in {"completed", "failed", "cancelled"}:
                            final = cur
                            break
                        time.sleep(0.2)

                    self.assertEqual(final.status, "completed", msg=final.error)
                    self.assertTrue(final.is_live_capture)
                    self.assertEqual(len(final.clips), 1)
                    self.assertIn("Captured", final.ai_note)
                    # Live captures must not poison URL cache for future live jobs
                    self.assertIsNone(_load_cached_source("https://www.twitch.tv/prostreamer", 720, CaptionLanguage.AUTO))
                    # Single-clip trim still works on live_job_id cache!
                    trimmed = job_manager.update_clip(
                        job_id=job_id,
                        rank=1,
                        patch=ClipUpdateRequest(start=0.5, end=5.5),
                    )
                    self.assertAlmostEqual(trimmed.duration, 5.0, delta=0.2)
                finally:
                    delete_job_output(job_id)

    def test_live_1h_limit_av_sync_and_multilang_caption_accuracy(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        from pydantic import ValidationError
        from app.caption_engine import transcribe_clip_offline_tiny

        # 1. 1-Hour (3600s) capture window validation
        req_1h = ClipRequest(url="https://www.twitch.tv/streamer", live_capture_seconds=3600, speech_model=SpeechModelPreset.SMALL)
        self.assertEqual(req_1h.live_capture_seconds, 3600)
        self.assertEqual(req_1h.speech_model, SpeechModelPreset.SMALL)
        with self.assertRaises(ValidationError):
            ClipRequest(url="https://www.twitch.tv/streamer", live_capture_seconds=3601)

        # 2. Live capture A/V alignment when video IDR starts 1.5s after audio
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            v_only = work / "v.mp4"
            a_only = work / "a.m4a"
            skewed_ts = work / "skewed_live.ts"
            subprocess.run(
                [_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:d=8", "-c:v", "libx264", "-preset", "ultrafast", str(v_only)],
                check=True,
            )
            subprocess.run(
                [_ffmpeg_exe(), "-y", "-v", "error", "-f", "lavfi", "-i", "sine=frequency=440:d=10", "-c:a", "aac", str(a_only)],
                check=True,
            )
            subprocess.run(
                [_ffmpeg_exe(), "-y", "-v", "error", "-itsoffset", "1.5", "-i", str(v_only), "-i", str(a_only), "-t", "9", "-c", "copy", "-output_ts_offset", "600", str(skewed_ts)],
                check=True,
            )
            cap_dir = work / "aligned"
            cap_dir.mkdir(parents=True, exist_ok=True)
            aligned_mp4 = _capture_live_stream_ffmpeg(
                selected_formats=[{"url": str(skewed_ts), "protocol": "file"}],
                info={"id": "skew1"},
                work_dir=cap_dir,
                platform="YouTube",
                capture_seconds=6,
            )
            starts = _probe_stream_starts(aligned_mp4)
            self.assertIn("video", starts)
            self.assertIn("audio", starts)
            self.assertLessEqual(abs(starts["video"] - starts["audio"]), 0.1)

            # 3. Hinglish livestream loanword transliteration
            hinglish = devanagari_to_hinglish("लाइव स्ट्रीम में गाइस ये क्लच देखो!")
            self.assertEqual(hinglish.lower(), "live stream mein guys ye clutch dekho!")

            # 4. Hook split prevents hook words from merging into main clip words
            ass_split = work / "hook_split.ass"
            srt_split = work / "hook_split.srt"
            write_highlighted_ass_and_srt(
                words=[
                    WordTimestamp(word="Watch", start=0.2, end=0.8),
                    WordTimestamp(word="this!", start=0.9, end=2.95),
                    WordTimestamp(word="Hello", start=3.0, end=3.5),
                    WordTimestamp(word="everyone", start=3.6, end=4.2),
                ],
                ass_path=ass_split,
                srt_path=srt_split,
                video_w=720,
                video_h=1280,
                clip_duration=5.0,
                aspect_ratio=AspectRatio.VERTICAL_CROP,
                highlight_color=HighlightColor.YELLOW,
                hook_split_sec=3.0,
            )
            srt_body = srt_split.read_text(encoding="utf-8")
            self.assertIn("Watch this!", srt_body)
            self.assertIn("Hello everyone", srt_body)
            self.assertNotIn("this! Hello", srt_body)

            # 5. Whisper VAD fallback + hallucination filter + Urdu->Hindi conversion + English language routing
            quiet_clip = work / "quiet_live.mp4"
            subprocess.run(
                [
                    _ffmpeg_exe(), "-y", "-v", "error",
                    "-f", "lavfi", "-i", "testsrc=size=320x240:rate=25:d=4",
                    "-f", "lavfi", "-i", "aevalsrc='0.03*sin(2*PI*440*t)':s=44100:d=4",
                    "-c:v", "libx264", "-preset", "ultrafast", "-c:a", "aac",
                    str(quiet_clip),
                ],
                check=True,
            )

            class _FakeModel:
                def __init__(self, mode: str):
                    self.mode = mode
                    self.calls = []

                def detect_language(self, audio_np, **kwargs):
                    if self.mode == "noisy_en":
                        return ("cy", 0.55, [])  # noisy false positive below 0.72 -> must keep English!
                    return ("ur", 0.75, [])

                def transcribe(self, audio_np, **kwargs):
                    self.calls.append(kwargs)
                    if self.mode == "vad_retry" and kwargs.get("vad_filter", True):
                        return iter([]), None
                    if self.mode == "noisy_en":
                        segs = [
                            SimpleNamespace(
                                text="Subtitles by Amara.org",
                                no_speech_prob=0.9,
                                avg_logprob=-1.5,
                                words=[SimpleNamespace(word="Subtitles", start=0.0, end=0.5)],
                            ),
                            SimpleNamespace(
                                text="Live clutch moment",
                                no_speech_prob=0.1,
                                avg_logprob=-0.2,
                                words=[
                                    SimpleNamespace(word="Live", start=0.5, end=0.9),
                                    SimpleNamespace(word="clutch", start=0.9, end=1.4),
                                    SimpleNamespace(word="moment", start=1.4, end=2.0),
                                ],
                            ),
                        ]
                        return iter(segs), None
                    # mode == "vad_retry" or "urdu_hi"
                    segs = [
                        SimpleNamespace(
                            text="یہ لائیو کلپ ہے",
                            no_speech_prob=0.1,
                            avg_logprob=-0.2,
                            words=[
                                SimpleNamespace(word="یہ", start=0.4, end=0.8),
                                SimpleNamespace(word="لائیو", start=0.8, end=1.3),
                                SimpleNamespace(word="کلپ", start=1.3, end=1.8),
                                SimpleNamespace(word="ہے", start=1.8, end=2.2),
                            ],
                        )
                    ]
                    return iter(segs), None

            fake_en = _FakeModel("noisy_en")
            with patch("app.caption_engine._get_offline_whisper", return_value=(fake_en, "small")):
                en_words = transcribe_clip_offline_tiny(quiet_clip, 0.0, 4.0, CaptionLanguage.ENGLISH)
            self.assertEqual([w.word for w in en_words], ["Live", "clutch", "moment"])
            self.assertEqual(fake_en.calls[0]["language"], "en")
            self.assertEqual(fake_en.calls[0]["task"], "transcribe")

            fake_vad = _FakeModel("vad_retry")
            with (
                patch("app.caption_engine._get_offline_whisper", return_value=(fake_vad, "small")),
                patch("app.caption_engine.translate_words_to_hindi", return_value=[
                    WordTimestamp(word="यह", start=0.4, end=0.8),
                    WordTimestamp(word="लाइव", start=0.8, end=1.3),
                    WordTimestamp(word="क्लिप", start=1.3, end=1.8),
                    WordTimestamp(word="है", start=1.8, end=2.2),
                ]),
            ):
                hinglish_words, cap_src, ai_used = get_clip_words(
                    video_path=quiet_clip,
                    segments=[],
                    clip_start=0.0,
                    clip_end=4.0,
                    audio=None,
                    mode=CaptionEngineMode.AUTO,
                    work_dir=work,
                    rank=1,
                    caption_language=CaptionLanguage.HINGLISH,
                )
            self.assertTrue(ai_used)
            self.assertEqual(cap_src, "offline_whisper_tiny")
            self.assertGreaterEqual(len(fake_vad.calls), 2)  # VAD retry happened cleanly
            self.assertEqual([w.word for w in hinglish_words], ["yeh", "live", "clip", "hai"])

    def test_max_50_clips_limit_validation_detection_and_routes(self) -> None:
        import asyncio
        import io
        from unittest.mock import patch

        import numpy as np
        from fastapi import UploadFile
        from pydantic import ValidationError

        from app.moment_detector import AudioAnalysis

        self.assertEqual(MAX_CLIPS_PER_JOB, 50)

        # 1. ClipRequest schema allows 1..50 and rejects <1 or >50
        req_50 = ClipRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", num_clips=50)
        self.assertEqual(req_50.num_clips, 50)
        with self.assertRaises(ValidationError):
            ClipRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", num_clips=51)
        with self.assertRaises(ValidationError):
            ClipRequest(url="https://www.youtube.com/watch?v=dQw4w9WgXcQ", num_clips=0)

        # 2. /api/inspect recommends up to 50 clips for long videos and preserves duration scaling
        long_insp = VideoInspection(
            video_id="vod50",
            platform="YouTube",
            title="Long Stream VOD",
            channel="Creator",
            duration=1200.0,
            thumbnail=None,
            heatmap=[],
            caption_languages=[],
        )
        short_insp = VideoInspection(
            video_id="vod10",
            platform="YouTube",
            title="Short Video",
            channel="Creator",
            duration=120.0,
            thumbnail=None,
            heatmap=[],
            caption_languages=[],
        )
        with patch("app.main.inspect_video", return_value=long_insp):
            self.assertEqual(
                inspect_source_video(InspectRequest(url="https://www.youtube.com/watch?v=vod50")).recommended_max_clips,
                50,
            )
        with patch("app.main.inspect_video", return_value=short_insp):
            self.assertEqual(
                inspect_source_video(InspectRequest(url="https://www.youtube.com/watch?v=vod10")).recommended_max_clips,
                10,
            )

        # 3. /api/clips and /api/clips/upload accept 50 clips and clamp >50 to 50
        with patch("app.main.job_manager.submit_job", side_effect=lambda req, platform: req) as submit_mock:
            submitted = create_clip_job(req_50)
            self.assertEqual(submitted.num_clips, 50)
            submit_mock.assert_called_once()

        with patch("app.main.job_manager.submit_local_file_job") as local_mock:
            import inspect as _inspect

            local_mock.side_effect = lambda job_id, video_path, title, req: req
            sig = _inspect.signature(create_local_clip_job)
            form_defaults = {
                k: p.default.default
                for k, p in sig.parameters.items()
                if k not in {"file", "num_clips"} and hasattr(p.default, "default")
            }
            for requested, expected in ((50, 50), (75, 50)):
                upload = UploadFile(filename="sample.mp4", file=io.BytesIO(b"fake-mp4-bytes"))
                created_job_id = None
                try:
                    res_req = asyncio.run(
                        create_local_clip_job(file=upload, num_clips=requested, **form_defaults)
                    )
                    self.assertEqual(res_req.num_clips, expected)
                    created_job_id = local_mock.call_args.kwargs["job_id"]
                finally:
                    if created_job_id:
                        delete_job_output(created_job_id)

        # 4. Moment detector produces 50 distinct ranked clips on both spacious (1800s) and tight (600s) timelines
        for total_dur in (1800.0, 600.0):
            n_10 = int(total_dur * 10)
            t_grid = np.linspace(0.0, total_dur, n_10, endpoint=False, dtype=np.float32)
            rms = (0.35 + 0.45 * np.abs(np.sin(t_grid * 0.4))).astype(np.float32)
            flux = (0.2 + 0.3 * np.abs(np.cos(t_grid * 0.7))).astype(np.float32)
            fake_audio = AudioAnalysis(
                rms_10hz=rms,
                flux_10hz=flux,
                silence_mask_10hz=np.zeros(n_10, dtype=bool),
                speech_band_10hz=np.full(n_10, 0.8, dtype=np.float32),
                modulation_10hz=np.full(n_10, 0.6, dtype=np.float32),
            )
            segs = [
                TranscriptSegment(
                    text=f"Here is why step {i} actually matters! Wait for this twist.",
                    start=float(i * 10),
                    end=float(i * 10 + 8),
                )
                for i in range(int(total_dur // 10))
            ]
            with patch("app.moment_detector.analyze_audio_signal", return_value=fake_audio):
                moments, _ = detect_best_moments(
                    video_path=Path("dummy.mp4"),
                    duration=total_dur,
                    num_clips=50,
                    target_duration=35,
                    segments=segs,
                )
            self.assertEqual(len(moments), 50)
            self.assertEqual([m.rank for m in moments], list(range(1, 51)))
            for m in moments:
                self.assertGreaterEqual(m.start, 0.0)
                self.assertLessEqual(m.end, total_dur)
                self.assertGreater(m.duration, 0.0)

        # 5. Auto hook banner generator stays unique across 50 clips
        used_hooks: set[str] = set()
        for m in moments:
            banner = generate_best_hook_banner(
                clip_text=m.title_snippet,
                video_title="Long Gaming & Tech Breakdown",
                moment=m,
                used_hooks=used_hooks,
            )
            self.assertTrue(banner)
        self.assertEqual(len(used_hooks), 50)

    def test_audit_hardening_routes_probe_and_trim_caption_sync(self) -> None:
        from types import SimpleNamespace
        from unittest.mock import patch
        import uuid
        import zipfile
        from fastapi import HTTPException

        from app.main import download_all_clips_zip, open_output_folder
        from app.models import GeneratedClip, JobStatus

        # 1. Invalid/internal job IDs must be rejected by download-all and open-folder
        for bad_id in ("_source_cache", "_music_cache", "../evil", "x"):
            with self.assertRaises(HTTPException) as ctx1:
                download_all_clips_zip(bad_id)
            self.assertEqual(ctx1.exception.status_code, 400)
            with self.assertRaises(HTTPException) as ctx2:
                open_output_folder(bad_id)
            self.assertEqual(ctx2.exception.status_code, 400)

        # 2. probe_video handles 'N/A' format duration and falls back to stream duration cleanly
        fake_ffprobe = SimpleNamespace(
            stdout=json.dumps({
                "format": {"duration": "N/A"},
                "streams": [{"codec_type": "video", "width": 1920, "height": 1080, "duration": "12.5"}],
            })
        )
        with patch("app.video_renderer.subprocess.run", return_value=fake_ffprobe):
            info = probe_video(Path("dummy.mkv"))
        self.assertEqual((info.width, info.height, info.duration, info.has_audio), (1920, 1080, 12.5, False))

        # 3. update_clip shifts word timestamps accurately on trim even if unchanged caption_text is passed,
        #    and strips the dropped prepended hook duration offset; download_all_clips_zip writes valid ZIP.
        job_id = f"aud_{uuid.uuid4().hex[:6]}"
        job_dir = OUTPUT_DIR / job_id
        job_dir.mkdir(parents=True, exist_ok=True)
        try:
            src_mp4 = job_dir / "source.mp4"
            subprocess.run(
                [
                    _ffmpeg_exe(), "-v", "error", "-y",
                    "-f", "lavfi", "-i", "testsrc=size=640x360:rate=24:duration=12",
                    "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=44100:duration=12",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
                    "-c:a", "aac", str(src_mp4),
                ],
                check=True,
            )
            clip_mp4 = job_dir / "clip_1.mp4"
            clip_mp4.write_bytes(b"placeholder")
            hook_words = [
                WordTimestamp(word="Hook", start=0.2, end=0.9),
                WordTimestamp(word="MainOne", start=2.5, end=3.4),
                WordTimestamp(word="MainTwo", start=4.5, end=5.4),
            ]
            job_obj = JobStatus(
                job_id=job_id,
                status="completed",
                stage="Completed",
                progress=100,
                duration=12.0,
                source_kept=True,
                request_options={
                    "aspect_ratio": "9:16-fit",
                    "quality": "720p",
                    "caption_language": "en",
                    "highlight_color": "yellow",
                    "caption_style": "classic",
                    "caption_position": "bottom",
                    "caption_scale": 1.0,
                    "encoder_mode": "cpu",
                },
                clips=[
                    GeneratedClip(
                        rank=1,
                        filename="clip_1.mp4",
                        video_url=f"/output/{job_id}/clip_1.mp4",
                        start=2.0,
                        end=10.0,
                        duration=10.0,  # 2.0s prepended hook + 8.0s clip
                        score=95.0,
                        caption_source="youtube_word_sync",
                        hook_start=6.0,
                        hook_end=8.0,
                        words=hook_words,
                    )
                ],
            )
            job_manager._register_job(job_obj)
            # Trim start forward by +1.0s (2.0 -> 3.0) while sending unchanged text:
            # old_hook_dur=2.0 and delta_s=1.0 => total 3.0s subtracted; Hook (0.2..0.9) dropped;
            # MainOne (2.5..3.4) -> (-0.5..0.4 -> clamped 0.0..0.4); MainTwo (4.5..5.4) -> (1.5..2.4)
            updated = job_manager.update_clip(
                job_id=job_id,
                rank=1,
                patch=ClipUpdateRequest(start=3.0, end=10.0, caption_text="Hook MainOne MainTwo"),
            )
            self.assertEqual(updated.caption_source, "youtube_word_sync")
            self.assertEqual([w.word for w in updated.words], ["MainOne", "MainTwo"])
            self.assertAlmostEqual(updated.words[0].start, 0.0, places=2)
            self.assertAlmostEqual(updated.words[0].end, 0.4, places=2)
            self.assertAlmostEqual(updated.words[1].start, 1.5, places=2)
            self.assertAlmostEqual(updated.words[1].end, 2.4, places=2)

            zip_resp = download_all_clips_zip(job_id)
            zip_path = Path(zip_resp.path)
            self.assertTrue(zip_path.exists())
            with zipfile.ZipFile(zip_path, "r") as zf:
                names = set(zf.namelist())
            self.assertIn("clip_1.mp4", names)
            self.assertNotIn("source.mp4", names)
        finally:
            delete_job_output(job_id)


if __name__ == "__main__":
    unittest.main()
