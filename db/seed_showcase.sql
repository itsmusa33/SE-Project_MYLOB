-- =============================================================================
-- MYLOB Personalized Feed: Realistic mock showcase seed (for live demos)
-- Keeps db/seed_demo.sql untouched for 5k-user / 50k-post NFR-03 scale tests.
-- Demo account: demo@mylob.app / DemoPassword123!
-- =============================================================================

BEGIN;

TRUNCATE users, posts, post_topics, user_interests, follows, interactions, seen_posts, trending_posts
    RESTART IDENTITY CASCADE;

INSERT INTO topics (slug, name) VALUES
    ('machine-learning', 'Machine Learning'),
    ('web-development',  'Web Development'),
    ('databases',        'Databases'),
    ('networking',       'Networking'),
    ('cybersecurity',    'Cybersecurity'),
    ('mobile-apps',      'Mobile Apps'),
    ('open-source',      'Open Source'),
    ('career',           'Career and Internships')
ON CONFLICT (slug) DO NOTHING;

-- 1. 18 realistic community members (17 peers + 1 demo login account)
INSERT INTO users (email, username, display_name, password_hash, onboarding_completed_at, created_at) VALUES
    ('ayesha.k@seecs.local',      'ayesha_k',     'Ayesha Khan',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '28 days', now() - interval '28 days'),
    ('bilal.m@seecs.local',       'bilal_m',      'Bilal Mahmood',   'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '26 days', now() - interval '26 days'),
    ('sara.tariq@seecs.local',    'sara_tariq',   'Sara Tariq',      'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '25 days', now() - interval '25 days'),
    ('hamza.dev@seecs.local',     'hamza_dev',    'Hamza Siddiqui',  'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '24 days', now() - interval '24 days'),
    ('zainab.sec@seecs.local',    'zainab_sec',   'Zainab Raza',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '23 days', now() - interval '23 days'),
    ('omar.net@seecs.local',      'omar_net',     'Omar Farooq',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '22 days', now() - interval '22 days'),
    ('fatima.ml@seecs.local',     'fatima_ml',    'Fatima Noor',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '21 days', now() - interval '21 days'),
    ('danish.db@seecs.local',     'danish_db',    'Danish Iqbal',    'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '20 days', now() - interval '20 days'),
    ('hina.mobile@seecs.local',   'hina_mobile',  'Hina Javed',      'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '19 days', now() - interval '19 days'),
    ('saad.oss@seecs.local',      'saad_oss',     'Saad Ahmed',      'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '18 days', now() - interval '18 days'),
    ('usman.sys@seecs.local',     'usman_sys',    'Usman Qureshi',   'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '17 days', now() - interval '17 days'),
    ('mariam.ux@seecs.local',     'mariam_ux',    'Mariam Bukhari',  'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '16 days', now() - interval '16 days'),
    ('ali.cloud@seecs.local',     'ali_cloud',    'Ali Hassan',      'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '15 days', now() - interval '15 days'),
    ('noor.ai@seecs.local',       'noor_ai',      'Noor Fatima',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '14 days', now() - interval '14 days'),
    ('talha.web@seecs.local',     'talha_web',    'Talha Zafar',     'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '13 days', now() - interval '13 days'),
    ('rabia.career@seecs.local',  'rabia_career', 'Rabia Sheikh',    'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '12 days', now() - interval '12 days'),
    ('kashif.lab@seecs.local',    'kashif_lab',   'Kashif Mehmood',  'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '11 days', now() - interval '11 days'),
    ('demo@mylob.app',            'demo_student', 'Demo Student',    'scrypt$16384$8$1$0JpH0PW/CvZRQuDX0ud5EA==$UQEKsohm4a6U5w+ioYgjzC8UoDJzOK4SDuR/eDmd3n0=', now() - interval '7 days',  now() - interval '7 days');

-- 2. 48 realistic posts (6 per hub_category across all 8 hubs)
WITH seed_posts(username, hub_category, title, body, metadata, like_count, comment_count, bookmark_count, age_interval, topic_slugs) AS (
    VALUES
    -- PROJECTS (6)
    ('hamza_dev', 'PROJECTS'::hub_category,
     'Built a local Postgres query visualizer for our DB lab',
     'Tired of squinting at raw EXPLAIN ANALYZE output in psql, so I put together a small React viewer that highlights Seq Scans, buffer hits, and loop multipliers. It reads pasted JSON plans client-side with zero uploads.',
     '{"repo": "github.com/hamza-dev/pgplan-lite", "stack": "React, TypeScript, PostgreSQL"}'::jsonb,
     46, 14, 29, interval '3 hours', ARRAY['databases', 'web-development', 'open-source']),

    ('fatima_ml', 'PROJECTS'::hub_category,
     'Urdu lecture transcript search using BM25 + small embeddings',
     'Indexed 140 recorded lecture transcripts from last semester and tested hybrid BM25 + multilingual MiniLM retrieval. Even on noisy classroom audio, top-5 recall jumped from 58% to 84% after basic punctuation cleanup.',
     '{"repo": "github.com/fatima-n/urdu-lecture-search", "stack": "Python, PyTorch, SQLite"}'::jsonb,
     61, 18, 37, interval '9 hours', ARRAY['machine-learning', 'databases']),

    ('hina_mobile', 'PROJECTS'::hub_category,
     'Offline-first campus shuttle tracker in Flutter',
     'Our shuttle schedule barely loads inside basement labs, so I cached route timetables locally and only diff-sync live stop ETAs when the signal returns. Cut median cold launch time down to 650ms on an older Android phone.',
     '{"repo": "github.com/hinaj/shuttle-offline", "stack": "Flutter, Dart, SQLite"}'::jsonb,
     34, 9, 17, interval '1 day 6 hours', ARRAY['mobile-apps', 'networking']),

    ('saad_oss', 'PROJECTS'::hub_category,
     'Minimal CLI to check GitHub Actions failures without opening a browser',
     'Wrote a 200-line Python CLI that prints just the failing step and last 40 log lines of the latest CI run. Saved me from tab-hopping while debugging schema migrations all week.',
     '{"repo": "github.com/saad-oss/cifail", "stack": "Python, httpx"}'::jsonb,
     28, 7, 15, interval '2 days 3 hours', ARRAY['open-source', 'web-development']),

    ('omar_net', 'PROJECTS'::hub_category,
     'Packet-loss simulator with tc-netem presets for distributed systems',
     'Wrapped common Linux tc netem commands into named profiles like lab-wifi, congested-hostel, and mobile-3g so our group could reproduce retry bugs consistently before the demo.',
     '{"repo": "github.com/omar-net/netem-profiles", "stack": "Shell, Python, Linux"}'::jsonb,
     22, 5, 19, interval '4 days 2 hours', ARRAY['networking', 'open-source']),

    ('zainab_sec', 'PROJECTS'::hub_category,
     'Automated secret scanner pre-commit hook tuned for student repos',
     'Most default scanners miss hardcoded FastAPI JWT keys and Postgres URLs inside docker-compose files. Added a lightweight regex + entropy check that runs in under 150ms before every git commit.',
     '{"repo": "github.com/zainab-sec/guardcommit", "stack": "Python, Git"}'::jsonb,
     52, 11, 41, interval '6 days', ARRAY['cybersecurity', 'open-source']),

    -- COURSES (6)
    ('danish_db', 'COURSES'::hub_category,
     'CS-220 indexing cheat sheet: B-tree vs partial vs covering indexes',
     'Condensed the week 8 lecture and three lab exercises into two pages with real EXPLAIN plans. The biggest takeaway for the quiz: partial indexes only get picked if your WHERE clause matches the index predicate.',
     '{"course_code": "CS-220", "instructor": "Dr. Tariq"}'::jsonb,
     74, 21, 58, interval '5 hours', ARRAY['databases']),

    ('noor_ai', 'COURSES'::hub_category,
     'Walkthrough of backprop on batch norm layers for ML Assignment 3',
     'Everyone in section B got stuck on the gradient sign for variance. Here is a step-by-step derivation written cleanly with a NumPy finite-difference check at the end so you can verify your implementation.',
     '{"course_code": "CS-370", "instructor": "Dr. Sana"}'::jsonb,
     53, 16, 44, interval '14 hours', ARRAY['machine-learning']),

    ('talha_web', 'COURSES'::hub_category,
     'Quick notes on CORS preflight requests before Web Eng lab 5',
     'If your browser throws a CORS error only on PUT or Authorization headers, check that your API handles OPTIONS and explicitly allows Authorization. Better yet, proxy /api through Vite during local dev.',
     '{"course_code": "SE-212", "instructor": "Prof. Nadeem"}'::jsonb,
     39, 10, 27, interval '1 day 18 hours', ARRAY['web-development', 'networking']),

    ('usman_sys', 'COURSES'::hub_category,
     'SE-200 architecture review notes: clean layering without over-engineering',
     'Summarizing what actually matters for the semester project viva: keep domain rules stdlib-only, put SQL behind repository ports, and be able to explain one concrete trade-off you chose to leave simple.',
     '{"course_code": "SE-200", "instructor": "Dr. Imran"}'::jsonb,
     68, 19, 49, interval '2 days 11 hours', ARRAY['web-development', 'databases', 'career']),

    ('omar_net', 'COURSES'::hub_category,
     'TCP congestion control lab: plotting cwnd with Wireshark CSV export',
     'Instead of manually capturing screenshots during the viva, export TCP stream lengths to CSV and plot them with matplotlib. Makes the switch from slow start to congestion avoidance impossible to miss.',
     '{"course_code": "CS-314", "instructor": "Dr. Kamran"}'::jsonb,
     25, 4, 16, interval '5 days 4 hours', ARRAY['networking']),

    ('zainab_sec', 'COURSES'::hub_category,
     'SQL injection vs parameterized queries: lab demo breakdown',
     'Put together the exact before/after snippets from Friday''s security lab showing why f-string SQL breaks on single quotes and how SQLAlchemy text() with bound params prevents injection cleanly.',
     '{"course_code": "CS-344", "instructor": "Dr. Asma"}'::jsonb,
     48, 8, 35, interval '8 days', ARRAY['cybersecurity', 'databases']),

    -- QUESTIONS_PROBLEMS (6)
    ('talha_web', 'QUESTIONS_PROBLEMS'::hub_category,
     'Cursor pagination skipping rows when new posts arrive mid-scroll?',
     'If a user loads page 1 ordered by created_at DESC and two new posts are inserted before they click Next, offset pagination duplicates items. Are you guys storing a snapshot list in cache or using keyset cursors on (score, id)?',
     NULL,
     31, 17, 14, interval '1 hour 20 minutes', ARRAY['databases', 'web-development']),

    ('ayesha_k', 'QUESTIONS_PROBLEMS'::hub_category,
     'Best way to prevent duplicate LIKE counts without locking the whole table?',
     'We tried checking SELECT EXISTS before INSERT, which still races on double-clicks. A partial unique index on (user_id, post_id, type) WHERE type IN (''LIKE'',''BOOKMARK'') with ON CONFLICT DO NOTHING fixed it—any downside at 100k rows?',
     NULL,
     44, 13, 26, interval '11 hours', ARRAY['databases']),

    ('bilal_m', 'QUESTIONS_PROBLEMS'::hub_category,
     'PyTorch DataLoader stalling on Windows when num_workers > 0',
     'My training loop flies in Colab but freezes at epoch 1 on Windows 11 whenever num_workers is above 0. Putting the loop under if __name__ == "__main__" helped once, still getting spawn overhead. Any fixes?',
     NULL,
     27, 15, 11, interval '1 day 2 hours', ARRAY['machine-learning']),

    ('hina_mobile', 'QUESTIONS_PROBLEMS'::hub_category,
     'Handling expired JWT tokens gracefully on mobile without losing drafts',
     'If someone spends 10 minutes writing a post and their 60-minute access token expires right before hitting Publish, redirecting straight to login wipes their text. Do you persist the draft locally or use silent refresh?',
     NULL,
     36, 12, 18, interval '2 days 8 hours', ARRAY['mobile-apps', 'cybersecurity', 'web-development']),

    ('omar_net', 'QUESTIONS_PROBLEMS'::hub_category,
     'Why does my Docker container connect to localhost Postgres on Mac but not Linux?',
     'One teammate uses Docker Desktop and another runs native Linux Docker; host.docker.internal failed inside the Linux runner. Switched both to compose service names, curious if there is a cleaner convention.',
     NULL,
     19, 9, 8, interval '4 days 9 hours', ARRAY['networking', 'web-development']),

    ('rabia_career', 'QUESTIONS_PROBLEMS'::hub_category,
     'How much detail do interviewers expect on university group projects?',
     'Preparing for backend internship screens and wondering whether to spend more time explaining the high-level architecture diagram or the one specific bug/index fix I owned personally.',
     NULL,
     57, 24, 33, interval '7 days 3 hours', ARRAY['career']),

    -- EVENTS_WORKSHOPS (6)
    ('kashif_lab', 'EVENTS_WORKSHOPS'::hub_category,
     'Hands-on Postgres Query Tuning Workshop this Thursday',
     'Bring a laptop with Docker or local psql. We will load 50,000 rows, break three slow queries on purpose, read EXPLAIN (ANALYZE, BUFFERS) together, and add the right composite and partial indexes.',
     '{"date": "Thursday, 4:00 PM", "venue": "Lab 3, SEECS", "seats": 40}'::jsonb,
     63, 14, 52, interval '2 hours', ARRAY['databases']),

    ('zainab_sec', 'EVENTS_WORKSHOPS'::hub_category,
     'Capture The Flag (CTF) beginner practice night — Friday evening',
     'Focused on web auth, JWT pitfalls, and basic SQLi challenges. No prior CTF experience needed; pairs will be formed on the spot so sophomores can team up with seniors.',
     '{"date": "Friday, 6:30 PM", "venue": "Seminar Hall B", "seats": 60}'::jsonb,
     54, 19, 43, interval '16 hours', ARRAY['cybersecurity', 'web-development']),

    ('fatima_ml', 'EVENTS_WORKSHOPS'::hub_category,
     'Paper reading circle: Simple baselines that beat complex recommenders',
     'Discussing why weighted linear ranking with recency decay and basic diversity caps still ships in production before deep models. Short 15-minute walkthrough followed by open Q&A.',
     '{"date": "Tuesday, 3:30 PM", "venue": "AI Lab Room 204", "seats": 25}'::jsonb,
     41, 11, 29, interval '1 day 10 hours', ARRAY['machine-learning']),

    ('saad_oss', 'EVENTS_WORKSHOPS'::hub_category,
     'First Open Source PR Sprint: docs, tests, and small bug fixes',
     'We curated 20 beginner-friendly issues across Python, TypeScript, and documentation repos. Mentors will help with fork/branch/PR workflows and writing clean commit messages.',
     '{"date": "Saturday, 11:00 AM", "venue": "Innovation Hub", "seats": 35}'::jsonb,
     37, 8, 22, interval '3 days 1 hour', ARRAY['open-source', 'career']),

    ('rabia_career', 'EVENTS_WORKSHOPS'::hub_category,
     'Mock technical interviews with alumni engineers next week',
     '45-minute 1:1 sessions covering data structures, REST API design, and project deep dives. Sign up with your resume PDF before Wednesday so interviewers can tailor questions.',
     '{"date": "Next Wednesday, 2:00 PM", "venue": "Auditorium Annex", "seats": 30}'::jsonb,
     72, 22, 61, interval '3 days 14 hours', ARRAY['career']),

    ('ali_cloud', 'EVENTS_WORKSHOPS'::hub_category,
     'Deploying FastAPI + React without burning free-tier credits',
     'Walking through minimal multi-stage Dockerfiles, health checks, private database networking, and same-origin reverse proxies on Railway and Vercel.',
     '{"date": "Monday, 5:00 PM", "venue": "Room 108", "seats": 50}'::jsonb,
     45, 9, 34, interval '6 days 5 hours', ARRAY['web-development', 'networking']),

    -- COLLABORATIONS (6)
    ('sara_tariq', 'COLLABORATIONS'::hub_category,
     'Looking for 1 backend teammate for our campus study-group matcher',
     'Frontend and Figma wireframes are already done. Need someone comfortable with FastAPI and PostgreSQL to wire up authentication, group filtering, and simple recommendation queries over the next 3 weeks.',
     '{"role": "Backend Engineer", "timeline": "3 weeks", "spots": 1}'::jsonb,
     26, 12, 19, interval '4 hours 15 minutes', ARRAY['web-development', 'databases']),

    ('fatima_ml', 'COLLABORATIONS'::hub_category,
     'Seeking help labeling 600 Urdu/English code-switched bug reports',
     'Building a small open dataset for classifying student repo issues (UI bug, SQL error, CI failure, setup). Anyone who labels 100+ rows gets co-author credit on the dataset release.',
     '{"role": "Data Annotator", "timeline": "10 days", "spots": 3}'::jsonb,
     33, 9, 21, interval '1 day', ARRAY['machine-learning', 'open-source']),

    ('hina_mobile', 'COLLABORATIONS'::hub_category,
     'Need an Android tester with an older device for offline sync checks',
     'Everything runs smoothly on Pixel 7 and the emulator, but I want to test SQLite migration speed and low-memory recovery on Android 11 or 12 hardware before submitting.',
     '{"role": "QA Tester", "timeline": "This weekend", "spots": 2}'::jsonb,
     18, 6, 9, interval '1 day 21 hours', ARRAY['mobile-apps']),

    ('mariam_ux', 'COLLABORATIONS'::hub_category,
     'Pairing with a frontend dev to redesign our lab booking calendar',
     'The current university portal takes 9 clicks just to reserve a lab bench. I have clean editorial mockups ready; looking for someone who cares about keyboard navigation and contrast.',
     '{"role": "Frontend Developer", "timeline": "2 weeks", "spots": 1}'::jsonb,
     42, 11, 25, interval '3 days 6 hours', ARRAY['web-development', 'open-source']),

    ('zainab_sec', 'COLLABORATIONS'::hub_category,
     'Forming a 4-person team for the regional cybersecurity qualifier',
     'We already cover web exploitation and cryptography. Looking for someone comfortable with reverse engineering or Linux forensics to round out the roster.',
     '{"role": "Forensics / RE", "timeline": "Next month", "spots": 1}'::jsonb,
     29, 8, 17, interval '5 days 12 hours', ARRAY['cybersecurity', 'networking']),

    ('usman_sys', 'COLLABORATIONS'::hub_category,
     'Review swap: trade architecture feedback before SE-200 submission',
     'Happy to review one other group''s repo structure, SQL schema, and test coverage if you return the favor on ours. Fresh eyes catch obvious edge cases faster than rereading our own code.',
     '{"role": "Peer Reviewer", "timeline": "3 days", "spots": 2}'::jsonb,
     38, 15, 22, interval '9 days', ARRAY['open-source', 'career']),

    -- GROUPS (6)
    ('danish_db', 'GROUPS'::hub_category,
     'Database Internals Reading Group — weekly 1-hour sessions',
     'Working through MVCC, WAL recovery, and B+ tree latching chapters together. We meet every Wednesday after afternoon labs; no prerequisite beyond basic SQL.',
     '{"members": 18, "meeting_day": "Wednesdays, 4:30 PM"}'::jsonb,
     35, 10, 28, interval '6 hours', ARRAY['databases']),

    ('ayesha_k', 'GROUPS'::hub_category,
     'Applied ML Study Guild — practical projects, less hype',
     'Every two weeks we pick one real dataset, establish a boring linear baseline first, and compare what actually improves evaluation metrics. Beginner-friendly.',
     '{"members": 42, "meeting_day": "Mondays, 5:00 PM"}'::jsonb,
     59, 16, 46, interval '19 hours', ARRAY['machine-learning']),

    ('omar_net', 'GROUPS'::hub_category,
     'Systems & Networking Hangout: Linux, DNS, TLS, and containers',
     'Small group debugging packet captures, firewall rules, and Nginx/Caddy configs together. Bring whatever broke in your homelab or assignment this week.',
     '{"members": 23, "meeting_day": "Thursdays, 5:30 PM"}'::jsonb,
     24, 6, 15, interval '2 days 15 hours', ARRAY['networking', 'cybersecurity']),

    ('hina_mobile', 'GROUPS'::hub_category,
     'Mobile Builders Circle (Flutter, Kotlin, SwiftUI)',
     'Sharing screen recordings of UI polish, offline storage patterns, and Play Store review rejections so we don''t all hit the same walls twice.',
     '{"members": 31, "meeting_day": "Fridays, 3:00 PM"}'::jsonb,
     30, 8, 20, interval '4 days 5 hours', ARRAY['mobile-apps']),

    ('saad_oss', 'GROUPS'::hub_category,
     'Campus Open Source Maintainers & Contributors Club',
     'We keep a shared board of student-maintained tools used on campus and organize monthly bug-bash afternoons with pizza and code reviews.',
     '{"members": 29, "meeting_day": "Saturdays, 2:00 PM"}'::jsonb,
     43, 12, 31, interval '6 days 18 hours', ARRAY['open-source', 'web-development']),

    ('rabia_career', 'GROUPS'::hub_category,
     'Internship & Resume Accountability Cohort (Summer Cycle)',
     'Weekly check-ins to track applications, swap concise resume critiques, and practice explaining trade-offs from real projects out loud.',
     '{"members": 54, "meeting_day": "Sundays, 7:00 PM"}'::jsonb,
     67, 21, 51, interval '10 days', ARRAY['career']),

    -- ACHIEVEMENTS (6)
    ('bilal_m', 'ACHIEVEMENTS'::hub_category,
     'Our team placed 2nd in the National Collegiate Programming Contest',
     'Solved 8 out of 11 problems with zero wrong submissions on the graph and DP tasks. Biggest lesson from the last hour: reading the constraints carefully saved us from writing an unnecessary segment tree.',
     '{"award": "2nd Place", "competition": "NCPC 2026"}'::jsonb,
     92, 27, 41, interval '25 minutes', ARRAY['career', 'machine-learning']),

    ('zainab_sec', 'ACHIEVEMENTS'::hub_category,
     'Finished my first disclosed bug bounty report (minor IDOR fix)',
     'Spotted an endpoint missing an ownership check in an open test program, wrote a minimal reproducible curl script, and got a clean patch confirmation three days later.',
     '{"award": "Accepted Report", "category": "Access Control"}'::jsonb,
     78, 19, 47, interval '12 hours', ARRAY['cybersecurity']),

    ('saad_oss', 'ACHIEVEMENTS'::hub_category,
     'First merged PR to SQLAlchemy docs and typing stubs',
     'Started by fixing a confusing partial-index example while building our SE-200 project. Maintainers were super helpful during review—if you''ve been putting off your first upstream PR, just start with docs.',
     '{"award": "Merged PR", "repo": "sqlalchemy/sqlalchemy"}'::jsonb,
     66, 14, 32, interval '1 day 14 hours', ARRAY['open-source', 'databases']),

    ('ali_cloud', 'ACHIEVEMENTS'::hub_category,
     'Cut our demo API p95 feed latency from 420ms down to 38ms',
     'Found an unindexed join inside the candidate query using EXPLAIN (ANALYZE, BUFFERS) on 50,000 seeded posts. One composite index and removing an accidental N+1 query solved it without touching ranking logic.',
     '{"metric": "p95: 420ms -> 38ms", "scale": "50k posts"}'::jsonb,
     84, 23, 55, interval '2 days 4 hours', ARRAY['databases', 'web-development']),

    ('mariam_ux', 'ACHIEVEMENTS'::hub_category,
     'Our accessibility audit got adopted by the university library site',
     'Keyboard focus traps and low-contrast search badges were blocking screen reader users. Submitted a concise report with CSS patches and they shipped all 11 fixes this morning.',
     '{"award": "Adopted Audit", "fixes": 11}'::jsonb,
     51, 13, 28, interval '5 days', ARRAY['web-development']),

    ('rabia_career', 'ACHIEVEMENTS'::hub_category,
     'Accepted a Summer Software Engineering Internship on the Data Platform team',
     'Sharing what actually helped: one well-tested backend project with real SQL migrations and honest load-test numbers stood out way more than ten half-finished tutorial clones.',
     '{"role": "SWE Intern", "team": "Data Platform"}'::jsonb,
     108, 34, 62, interval '11 days', ARRAY['career', 'databases']),

    -- COMMUNITY_DISCUSSIONS (6)
    ('usman_sys', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'Unpopular opinion: modular monoliths beat microservices for 95% of student teams',
     'Splitting a 4-person project into five services usually just trades clear function calls for network timeouts and five Dockerfiles. Clear package boundaries inside one repo give you almost all the benefits with none of the ops tax.',
     NULL,
     89, 36, 44, interval '7 hours', ARRAY['web-development', 'career']),

    ('ayesha_k', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'Why explainability in feed ranking actually builds user trust',
     'Adding a simple breakdown showing how much of a score came from topic interest, recency, engagement, and following changed how testers reacted to our feed immediately—even when the order stayed identical.',
     NULL,
     58, 17, 31, interval '22 hours', ARRAY['machine-learning', 'web-development']),

    ('danish_db', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'Should we ban raw ORMs in DB courses until everyone writes 20 real joins?',
     'Half the bugs I helped debug this semester came from devs not realizing their ORM fired 40 SELECT queries inside a loop. Starting with explicit SQL and parameter binding makes every abstraction click later.',
     NULL,
     76, 31, 29, interval '2 days 1 hour', ARRAY['databases']),

    ('mariam_ux', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'Quiet typography beats flashy card grids for reading-heavy tools',
     'Spent the week stripping heavy drop shadows, neon gradients, and extra borders out of our feed UI. Reading 15 posts in a row feels noticeably calmer when spacing and type hierarchy do the work.',
     NULL,
     64, 15, 39, interval '3 days 10 hours', ARRAY['web-development', 'mobile-apps']),

    ('talha_web', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'Commit messages that sound human vs boilerplate templates',
     'Reading git log should tell you why a fix happened, not drown you in generated paragraphs. Short imperative summaries paired with one clear test name beat walls of filler text every time.',
     NULL,
     47, 12, 18, interval '6 days 12 hours', ARRAY['open-source', 'career']),

    ('kashif_lab', 'COMMUNITY_DISCUSSIONS'::hub_category,
     'What single debugging habit saved you the most hours this semester?',
     'Mine is verifying assumptions against the real database and real HTTP responses instead of trusting in-memory mocks alone. Curious what everyone else learned the hard way.',
     NULL,
     71, 28, 36, interval '8 days 6 hours', ARRAY['databases', 'web-development', 'open-source'])
),
inserted_posts AS (
    INSERT INTO posts (
        author_id, hub_category, title, body, metadata,
        like_count, comment_count, bookmark_count, created_at
    )
    SELECT
        u.id,
        sp.hub_category,
        sp.title,
        sp.body,
        sp.metadata,
        sp.like_count,
        sp.comment_count,
        sp.bookmark_count,
        now() - sp.age_interval
    FROM seed_posts sp
    JOIN users u ON u.username = sp.username
    RETURNING id, title
)
INSERT INTO post_topics (post_id, topic_id)
SELECT
    ip.id,
    t.id
FROM inserted_posts ip
JOIN seed_posts sp ON sp.title = ip.title
CROSS JOIN LATERAL unnest(sp.topic_slugs) AS s(topic_slug)
JOIN topics t ON t.slug = s.topic_slug;

-- 3. Realistic social graph (including demo_student following 5 active authors)
WITH follow_pairs(follower, followee) AS (
    VALUES
    ('demo_student', 'hamza_dev'),
    ('demo_student', 'danish_db'),
    ('demo_student', 'fatima_ml'),
    ('demo_student', 'usman_sys'),
    ('demo_student', 'ali_cloud'),
    ('ayesha_k', 'fatima_ml'),
    ('ayesha_k', 'noor_ai'),
    ('ayesha_k', 'danish_db'),
    ('ayesha_k', 'usman_sys'),
    ('bilal_m', 'fatima_ml'),
    ('bilal_m', 'hamza_dev'),
    ('bilal_m', 'saad_oss'),
    ('sara_tariq', 'mariam_ux'),
    ('sara_tariq', 'talha_web'),
    ('sara_tariq', 'danish_db'),
    ('hamza_dev', 'danish_db'),
    ('hamza_dev', 'saad_oss'),
    ('hamza_dev', 'ali_cloud'),
    ('hamza_dev', 'talha_web'),
    ('zainab_sec', 'omar_net'),
    ('zainab_sec', 'ali_cloud'),
    ('zainab_sec', 'kashif_lab'),
    ('omar_net', 'zainab_sec'),
    ('omar_net', 'ali_cloud'),
    ('omar_net', 'usman_sys'),
    ('fatima_ml', 'ayesha_k'),
    ('fatima_ml', 'noor_ai'),
    ('fatima_ml', 'bilal_m'),
    ('danish_db', 'kashif_lab'),
    ('danish_db', 'usman_sys'),
    ('danish_db', 'ali_cloud'),
    ('hina_mobile', 'mariam_ux'),
    ('hina_mobile', 'talha_web'),
    ('hina_mobile', 'saad_oss'),
    ('saad_oss', 'hamza_dev'),
    ('saad_oss', 'zainab_sec'),
    ('saad_oss', 'kashif_lab'),
    ('usman_sys', 'danish_db'),
    ('usman_sys', 'rabia_career'),
    ('usman_sys', 'kashif_lab'),
    ('mariam_ux', 'talha_web'),
    ('mariam_ux', 'hina_mobile'),
    ('mariam_ux', 'sara_tariq'),
    ('ali_cloud', 'hamza_dev'),
    ('ali_cloud', 'danish_db'),
    ('ali_cloud', 'omar_net'),
    ('noor_ai', 'fatima_ml'),
    ('noor_ai', 'ayesha_k'),
    ('talha_web', 'mariam_ux'),
    ('talha_web', 'hamza_dev'),
    ('rabia_career', 'usman_sys'),
    ('rabia_career', 'saad_oss'),
    ('kashif_lab', 'danish_db'),
    ('kashif_lab', 'zainab_sec')
)
INSERT INTO follows (follower_id, followee_id, created_at)
SELECT f1.id, f2.id, now() - interval '6 days'
FROM follow_pairs fp
JOIN users f1 ON f1.username = fp.follower
JOIN users f2 ON f2.username = fp.followee;

-- 4. Explicit onboarding interests (3-4 per user at 0.600)
WITH interest_pairs(username, topic_slug) AS (
    VALUES
    ('demo_student', 'machine-learning'),
    ('demo_student', 'web-development'),
    ('demo_student', 'databases'),
    ('ayesha_k', 'machine-learning'),
    ('ayesha_k', 'databases'),
    ('ayesha_k', 'web-development'),
    ('bilal_m', 'machine-learning'),
    ('bilal_m', 'career'),
    ('bilal_m', 'open-source'),
    ('sara_tariq', 'web-development'),
    ('sara_tariq', 'databases'),
    ('sara_tariq', 'mobile-apps'),
    ('hamza_dev', 'databases'),
    ('hamza_dev', 'web-development'),
    ('hamza_dev', 'open-source'),
    ('zainab_sec', 'cybersecurity'),
    ('zainab_sec', 'networking'),
    ('zainab_sec', 'databases'),
    ('omar_net', 'networking'),
    ('omar_net', 'cybersecurity'),
    ('omar_net', 'open-source'),
    ('fatima_ml', 'machine-learning'),
    ('fatima_ml', 'databases'),
    ('fatima_ml', 'open-source'),
    ('danish_db', 'databases'),
    ('danish_db', 'web-development'),
    ('danish_db', 'career'),
    ('hina_mobile', 'mobile-apps'),
    ('hina_mobile', 'web-development'),
    ('hina_mobile', 'networking'),
    ('saad_oss', 'open-source'),
    ('saad_oss', 'web-development'),
    ('saad_oss', 'databases'),
    ('usman_sys', 'web-development'),
    ('usman_sys', 'databases'),
    ('usman_sys', 'career'),
    ('mariam_ux', 'web-development'),
    ('mariam_ux', 'mobile-apps'),
    ('mariam_ux', 'open-source'),
    ('ali_cloud', 'networking'),
    ('ali_cloud', 'databases'),
    ('ali_cloud', 'web-development'),
    ('noor_ai', 'machine-learning'),
    ('noor_ai', 'career'),
    ('noor_ai', 'open-source'),
    ('talha_web', 'web-development'),
    ('talha_web', 'databases'),
    ('talha_web', 'open-source'),
    ('rabia_career', 'career'),
    ('rabia_career', 'web-development'),
    ('rabia_career', 'databases'),
    ('kashif_lab', 'databases'),
    ('kashif_lab', 'cybersecurity'),
    ('kashif_lab', 'open-source')
)
INSERT INTO user_interests (user_id, topic_id, affinity, is_explicit, created_at, updated_at)
SELECT u.id, t.id, 0.600, TRUE, now() - interval '5 days', now() - interval '5 days'
FROM interest_pairs ip
JOIN users u ON u.username = ip.username
JOIN topics t ON t.slug = ip.topic_slug;

-- 5. Trending posts (top posts from last 72h by engagement_raw, matching FR-22)
INSERT INTO trending_posts (post_id, trend_score, computed_at)
SELECT
    p.id,
    p.engagement_raw,
    now()
FROM posts p
JOIN users u ON u.id = p.author_id AND u.deleted_at IS NULL
WHERE p.deleted_at IS NULL
  AND p.created_at >= now() - make_interval(hours => 72)
ORDER BY p.engagement_raw DESC, p.created_at DESC, p.id DESC
LIMIT 100;

COMMIT;

ANALYZE;
