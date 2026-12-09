# ALVIX AI & content-generation layer

All modules are in `alvixapp/`. SDK: `google-genai` (`genai.Client(api_key=...).models.generate_content`), model **`gemini-2.5-flash`**, `response_mime_type="application/json"`, temperature 0.3–0.4. Key: `GEMINI_API_KEY` (env/settings). Every AI path has a deterministic fallback, so the app runs without keys.

| Module | Responsibility | Main entry points | External calls |
|---|---|---|---|
| `ai_services.py` | Course curriculum, level content & day plan, assignment + quiz per day, topic slide decks | `generate_course_with_gemini` (= `generate_course_content_with_ai`), `get_curated_level_content_and_plan`, `generate_level_content_and_plan_with_ai`, `build_track_assignment_and_quiz`, `generate_lesson_slide_deck_with_ai` | Gemini |
| `ai_helpers.py` | Key getters, `log_ai_generation` → `AIGenerationLog`, YouTube lookup, assignment/quiz gen, certificate remarks (rule-based) | `fetch_top_mentor_video`, `generate_assignment_and_quiz` | YouTube Data API v3 search (timeout 8 s), Gemini |
| `course_recommendation.py` | Filter catalog by interest/goal, ask Gemini to pick 1 course + level + reason; validated against DB | `suggest_best_fit_course_with_ai(user, interest_area, goal, expectations) -> (course, reason, level)` | Gemini |
| `course_tier_service.py` | Create Beginner/Intermediate/Advanced `CourseLevel`s, canonical lessons, clone them per student | `create_course_tiers_and_curriculum`, `fetch_and_enroll_student_in_level`, `sync_student_lessons_from_canonical` | none (`use_ai=False`) |
| `deep_curriculum_service.py` | University-benchmarked modules → academic lessons → slides → canonical `DailyLesson` + `LessonTask` | `generate_deep_university_curriculum(level, force, use_ai)` | Gemini (timeout misconfigured, see known issues) |
| `ppt_generator.py` | Build 13+ slide lecture from lesson content, 450–650-word narrations, render `.pptx` (python-pptx), MP3 narration | `build_dynamic_slides_from_content`, `enrich_lecture_with_narrations`, `get_or_generate_lesson_lecture`, `generate_lesson_ppt_bytes` | edge-tts (`en-US-ChristopherNeural`) → `MEDIA_ROOT/lectures/lesson_<id>/slide_N.mp3` |
| `ppt_service.py` | Teacher-uploaded PPTX → slides + explanations + audio (background thread); player payload | `process_lesson_ppt_upload`, `ensure_lesson_slides_and_explanations`, `build_player_payload` | Gemini per slide, edge-tts → gTTS |
| `copy_detection.py` | Assignment integrity: paste telemetry + peer similarity (difflib) + AI-text heuristic | `evaluate_submission_copy_risk(...) -> (level, peer_sim, ai_prob, details)` | none |
| `certificate_service.py` | Per-day score (20/40/40), grade bands, pass at 35 %, create/refresh `Certificate` | `calculate_course_performance`, `update_or_create_student_certificate` | none |
| `certificate_pdf.py` | Draw certificate with Pillow → PDF | `generate_certificate_pdf_bytes(cert)` | none (uses Windows fonts dir) |
| `qr_generator.py` | Hand-written QR encoder (v1–4, ECC L) → data URI | `generate_qr_base64_data_uri` | none |
| `pdf_utils.py` | Lesson PDF — **broken, unused** | `create_lesson_pdf` | — |

## Lifecycle (student)
1. Signup → OTP (console email) → login → **assessment** (`StudentProfileAssessmentForm`: interest, goal, expectations ≥ 20 chars).
2. `suggest_best_fit_course_with_ai` → `/suggested_courses/` → enrol: `create_course_tiers_and_curriculum` + `fetch_and_enroll_student_in_level` clones canonical `DailyLesson`s into a `GeneratedCourse`.
3. Daily lesson page builds/caches `presentation_data` (slides + narration); the browser plays it with the Inara avatar and speech synthesis, pinging `/lesson/<id>/watch-time/` while it plays.
4. Assignment (with paste/typing telemetry → copy risk) and quiz (≥ 50 % unlocks next day).
5. Each submission recalculates the `Certificate`; unlocks when all days are done and score ≥ 35 %. Public verify page + PDF + QR.

## Root-level dev scripts (not runtime)
- `generate_avatar_assets.py` — draws the 4 Inara PNG frames into `public/assets/avatar/` (keep).
- `update_ai_services.py` — stale source-patching script with a wrong path; do not re-run.
- `check_overlays.py`, `inspect_*.py` — debug greps hard-coded to another machine's path (`d:/ALIF/...`); safe to delete.

## Tier content (`tier_curriculum.py`)
- Tiers are benchmarked to the QS 2027 top 3 from different countries: Beginner = ETH Zurich (CH), Intermediate = Imperial College London (UK), Advanced = MIT (US). `TIER_PROFILES` holds each university's teaching style; both Gemini prompts (`generate_level_content_and_plan_with_ai`, `deep_curriculum_service.generate_curriculum_with_gemini`) include it plus "cover only this tier, stay on this course".
- `course_domain()` picks the subject area (web, mobile, ai, data, security, design, software_design, cs, or generic). The deterministic fallback uses `DOMAIN_TIER_TOPICS` (CS courses keep `UNIVERSITY_LEVEL_TOPICS`), so tiers never repeat and non-CS courses never get CS topics.
- `manage.py rebuild_tier_content [--dry-run] [--course X] [--no-ai] [--deep] [--include-students]` regenerates saved tiers. It never deletes student progress or submissions; `--include-students` only refreshes the text/assignment/quiz of students' lesson copies.

## Lecture slides (`lecture_deck.py`, `slide_visuals.py`)
- `build_topic_deck(lesson)` builds the slides from the lesson's own topic (`CourseLevel.content_topics`) and the points listed in its text: cover, roadmap, one slide per point of the day, topic map, workflow diagram (`visual_steps`), code only when the curriculum has real code, a real-world case, mistakes and tips, assignment, quiz and summary. Wording follows the course's subject area, so design and data courses get no programming slides.
- A topic spread over several days studies different points each day (`day_focus`). Titles read `Day N: <topic> - Part k of n`. The day's assignment and quiz come from `topic_assignment_and_quiz`, and the wrong quiz answers are points from other lessons of the same course.
- Pictures: the cover and case-study slides use the course photo (`course_cover_url`), and other slides use a topic illustration from `static/images/topics/*.svg`, matched on the slide title, then the topic, then the course. Code, quiz and workflow slides get no picture. The player only shows `image_url` values under `/static/`, `/media/` or `https://`.
- `DECK_VERSION`: saved generated decks from an older version are rebuilt on the next view, and their old narration audio is deleted. Decks from uploaded PowerPoints are never rebuilt.
- Admin and student lessons match:
  - A student's lesson page shows the deck of the admin (canonical) lesson for the same tier and day.
  - `sync_student_lessons_from_canonical` copies the title, text, module links and assignment/quiz on every fetch or sync.
  - Once a student has submitted for a day, that day's assignment and quiz stay as they were.
  - Progress is never touched.

## Tier rebuilds (`course_tier_service.rebuild_level`)
- `rebuild_level(level, use_ai)` runs in this order: topics and day lessons (AI, or the built-in curriculum when AI is off or fails), then modules, academic lessons and curriculum slides from those topics (`link_day_lessons_to_modules`), then `sync_level_students`. The admin Regenerate button uses it.
- The backup curriculum builder makes modules from the tier's own topics for every course, CS included, so tiers never share modules, lessons or slides.
- Curriculum slides are the `PresentationSlide` rows with `daily_lesson` null. The admin view, the "already generated" check and force-regenerate only touch those, never lesson decks or students' copies.
- `CourseLevel.curriculum_version` against `CURRICULUM_VERSION`: the Docker start command runs `rebuild_tier_content --stale-only --no-ai` in the background on every deploy, which rebuilds tiers built by older rules once. Bump `CURRICULUM_VERSION` whenever the tier-content rules change.
- `sync_student_lessons_from_canonical` runs a fixed number of queries (about 10–13) rather than several per lesson.

## Teaching slides (`teaching_content.py`)
- Every point slide carries `teaching`: explanation, example, class activity, discussion question, teacher tip and takeaway. Built-in, subject-aware text (`fallback_point_content`) fills it instantly, and the deck records `teaching_source: 'built-in'`.
- `start_ai_enrichment(lesson)` runs Gemini once per admin lesson in a background thread after the first view. It only starts when a key is set. `enrich_deck_with_ai` validates the answer, swaps the text in (`teaching_source: 'ai'`) and removes that slide's old audio. Nobody waits for it, and students get the new text on their next view.
- Every slide gets `layout: 'teaching'`. The player's `renderTeachingSlide` draws a separate design for each slide type, and the explanation panel reads `concept_explanation`, `real_world_example` and `key_takeaway`.
- PowerPoint download: key-point slides have their own layout with a picture. Topic SVGs use the PNG copies in `static/images/topics/png/`, so re-export the PNG whenever you add or change an SVG. Every slide gets teacher speaker notes: tip, activity, question, quiz answers and what to say.
- `get_gemini_api_key()` returns an empty key during `manage.py test`, and every AI call reads the key through it.

## Lecture narration and whiteboard pen
- Topic decks (`narration_source: 'slides'`) build each slide's narration in `lecture_deck.lecture_segments`. It is made only from what is on the slide and split into `narration_segments` of `{target, text}`. `narration` is the parts joined with single spaces. `enrich_lecture_with_narrations`, the 30-minute padding and `_pick_narration` all leave this narration alone.
- In the player, `renderTeachingSlide` marks elements with `data-pen="<target>"`, plus `data-pen-style="circle"` for pictures, steps and topic chips. `penSetup` adds an SVG layer and a pen icon. The spoken position picks the part: audio `timeupdate` (time ÷ duration), speech `onboundary` (character index) or the muted timer. `penGo` then underlines or circles that element, draws arrows between workflow steps, and fades earlier strokes. Keep the `data-pen` names in the renderer and `lecture_segments` in step.

## Real slide pictures (`image_search.py`)
- `attach_web_images` gives every key-point slide, and the case slide, a licensed picture of its topic. It tries search phrases from most to least specific (`candidate_queries`): Gemini's `image_query`, then the point plus the subject area, then the point's main words, then the subject alone. A picture is never used twice in one lesson. Providers are Google Programmable Search when `GOOGLE_CSE_API_KEY` and `GOOGLE_CSE_ID` are set (Creative Commons images only), then Wikimedia Commons, then Openverse. The last two need no key.
- Each slide stores the picture's address with `image_credit` (author · licence · provider). The player and the PowerPoint show the credit. `cached_image_bytes` downloads a picture only when a PowerPoint is built, into `MEDIA_ROOT/slide_images`.
- When it runs:
  - right after a course is generated, through `start_level_enrichment` in a background thread;
  - after a tier is rebuilt (`rebuild_level`: in the background from the web, directly from the management command);
  - on a lesson's first view if its deck still needs it (`needs_enrichment`).
  - `images_searched` makes sure each deck is searched only once. If nothing is found, the slide keeps its topic illustration.
- Slides contain no instructions to the teacher. Point slides show an explanation, key ideas (from AI), an example, why it matters or a mistake to avoid, something to remember, and the picture.
- Tests never use the network: `search_images` returns nothing while tests run, unless a test sets `allow_in_tests` and replaces `requests.get`.

## Picture relevance and the teaching PowerPoint
- A web picture is accepted only when its title shares a meaningful word, or word stem, with the slide's point or Gemini's search phrase (`key_terms`, `is_relevant`). Generic subject words such as "mobile", "app" or "view" don't count, and the subject is never searched on its own. If nothing relevant is found, the slide keeps its drawn illustration. `IMAGES_VERSION` (now 2) triggers a fresh search for decks searched under older rules: `reset_web_images` puts the drawn pictures back first.
- `TEACHING_SCHEMA` (now 2): AI text written in an older format, without key ideas or "why it matters", is generated again.
- `ppt_teaching.py` holds the PowerPoint layouts for topic decks, one per slide type. Boxes are sized to their text (`text_height`), sparse slides fill the page, and empty cards are never drawn. Web picture credits go on a final "Image credits" slide, not on the slide face. In the player, the credit appears as the picture's hover tooltip.

## Lectures, tools, 2-minute script and speed
- **Lectures:** every day is its own lecture (`lecture_deck.plan_lectures`). The topics' study points become the 12 lectures, picked evenly when there are more points than days. A day title is `Day N: <lecture>`, and its text keeps `Topic: <topic>` for the topic it belongs to. Each lecture has three parts (`lecture_aspects`), and Gemini gives each part a specific `heading`, 3–4 key ideas and its content. `CURRICULUM_VERSION` is 2, so on deploy, tiers built with the old "Part 1 of 3" days are rebuilt.
- **Tools slide:** day 1 of every tier gets a "Tools you will use" slide from `subject_tools.SUBJECT_TOOLS`. The lists are curated per subject and tier, and each tool shows a price label: Free, Free plan or Paid.
- **Lecture script:** `teaching_content.ai_lecture_script` asks Gemini to expand each slide's narration parts, keeping their pen targets, to about 280–340 words, roughly two minutes. Slides are sent in parallel batches of 6. An answer is used only if it keeps the targets and has at least 220 words (`SCRIPT_MIN_WORDS`). It runs last in `enrich_lesson_deck`, after the text and pictures, and `script_version` records that it ran. Without a Gemini key, slides keep the shorter built-in narration.
- **Speed:**
  - Creating a course fetches the three tiers' AI plans in parallel (`_prefetch_tier_plans`).
  - `write_level_plan` and the curriculum builder use bulk queries: about 134 queries for a whole course instead of 524.
  - Tier rebuilds build modules without a second Gemini call.
  - Background slide preparation handles day 1 of every tier first, 4 lessons at a time on PostgreSQL and one at a time on SQLite.

## Admin modules = the students' course
- A tier's modules are built from its real lectures (`deep_curriculum_service.tier_lecture_groups`): one module per topic, in the tier's topic order. A module's lessons are that topic's day lectures, with exactly the titles and days students see. Day lessons link to their module lesson by title. Whenever a tier's lectures change, `create_course_tiers_and_curriculum` regenerates its modules (`write_level_plan` reports changes).
- `generate_deep_university_curriculum` locks the tier row and always replaces its modules and curriculum slides, never adding to them. Two generations running at once used to leave a second set. Migration `0019` deletes the extra copies already saved, keeping the first module per tier position, and `CURRICULUM_VERSION` 3 rebuilds every tier's modules from its lectures on deploy.

## The AI teaches the whole lecture
- The built-in narration is only a short placeholder: each slide's own parts plus a recap, with no generic study advice. Gemini (as Inara, the only teacher) writes every slide's 320–380-word explanation. It sees the whole lecture outline and is told never to repeat itself (`SCRIPT_VERSION` 3).
- `lecture_deck.dedupe_lecture` removes any sentence already said earlier in a lecture, for both built-in and AI text.
- `manage.py prepare_lectures` prepares every lecture that still needs something (deck, Gemini text and script, pictures), first lectures first. The Docker start command runs it in the background after `rebuild_tier_content --stale-only` on every deploy.
