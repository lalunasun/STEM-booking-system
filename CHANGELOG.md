# Changelog

## 2026-11-23

- Unified the Room 3 split board to a green-only palette: Room 3A uses deep green, Room 3B uses green, and the unassigned section uses a light neutral green.
- Removed empty-state text from Room 3A/3B; teacher and student labels now appear only when real assignments exist, while the column height remains stable.
- Added auditable, date-aware room migrations. The confirmed Room 4 / Michael move to Library uses an effective date of 2026-09-08, includes both occupied and empty class sessions, preserves Room 4 in earlier schedule history, and keeps migrated class ownership with Michael for teacher reporting.
- Added an optional class-session teacher field so mixed-teacher rooms such as Library do not inherit the wrong room-level teacher in reports.
- Production deployment record:
  - Deployed as `/home/ubuntu/deployments/csaa-room4-library-20261123-v1`.
  - Pre-deployment and final cutover database backups are stored under `/home/ubuntu/backups/room4-library-20261123-101816` and passed SQLite integrity checks.
  - Migration `0069_room_migration_and_class_teacher` applied successfully.
  - Migration reference `room4-michael-to-library-2026` moved 85 class sessions: 84 available, 1 unavailable, 49 with enrollment records, and 36 empty. All 85 retain Michael as their class teacher.
  - The existing Library class remained unchanged; four Room 4 course-permission rules were merged into Library without removing Library's existing settings.
  - History verification resolved 2026-09-07 to Room 4 and 2026-09-08 to Library.
  - Verification passed: Django check, 137 backend tests, frontend production build, HTTP pages/assets, Schedule API, Class Sessions API, teacher report, and active systemd service.

## 2026-11-22

- Added enrollment-level teacher and Room 3 section history without splitting the physical room:
  - Each formal enrollment can now retain teacher, section, effective date, optional end date, and source note.
  - The daily Schedule shows the active section and teacher beside each regularly enrolled student.
  - Teacher enrollment/expiry reporting uses the active enrollment assignment first and keeps the existing room/day teacher setting as a fallback.
  - Temporary daily reschedules do not change the student's regular teacher ownership.
  - Room 3 remains one physical room with its existing shared capacity, attendance, comments, freezes, and room permissions.
  - The normal Schedule view displays Room 3A and Room 3B as fixed side-by-side columns; adjustment mode retains course-based targets so drag/drop behavior is unchanged.
  - Room 3 uses a compact 470px split layout with a 2px internal A/B divider; every independent room remains 230px wide.
  - Unassigned or temporary Room 3 students appear in a separate highlighted area instead of being silently placed in either section.
- Added a preview-first `sync_room3_split` command for the school-confirmed Tuesday-Friday Room 3 allocation:
  - Base effective date is 2026-09-08.
  - A student's assignment never starts before the student's actual enrollment or transfer start date.
  - Consecutive enrollment records created by a course change retain the same confirmed teacher, preserving the full assignment history.
  - Zachary-L2017 therefore begins the Room 3B/Harsh assignment on the actual Room 3 enrollment start date, 2026-11-24.
  - Saturday, Sunday, and the separate Room 4-to-Library discussion are intentionally excluded from this change.
- Added migration `0068_enrollment_teacher_assignment.py` and regression coverage for effective dates, Schedule output, and teacher report precedence.

Verification required before production deployment:

- Preview the confirmed AWS matches with `python manage.py sync_room3_split`.
- Apply only when the preview has no unmatched or ambiguous rows using `python manage.py sync_room3_split --apply`.
- Run Django checks/tests and the frontend production build.

Production deployment record:

- Deployed to AWS Lightsail on 2026-11-22 as `/home/ubuntu/deployments/csaa-room3-split-20261122-v1`.
- Pre-deployment database and source backups were saved under `/home/ubuntu/backups/room3-split-20261122-20261122-054648`.
- Migration `0068_enrollment_teacher_assignment` applied successfully.
- The confirmed weekday allocation produced 47 enrollment-history assignments for 39 school-listed student/slot placements; the additional records preserve course-change history.
- Local verification passed: Django check, 133 backend tests, and the frontend production build.
- Production verification passed: service active; login, student, Schedule API, and teacher renewal report returned HTTP 200; Zachary-L2017 resolved to Room 3B / Harsh from 2026-11-24.
- A follow-up AWS audit found three current/future weekday enrollment records outside the confirmed school split: Johnny-J2017 (Fri 18:00-19:00), Lucas-C2012 (Tue 16:00-17:00), and Winston-L2016 (Wed 18:00-19:00). Their section assignments remain intentionally blank pending school confirmation.
- Added the school-confirmed Saturday and Sunday Room 3 teacher allocation received on 2026-11-22:
  - Jayson and Tathony use Room 3A; Anna uses Room 3B.
  - Frozen enrollments retain their section/teacher assignment while remaining hidden during the freeze period.
  - The import supports reviewed partial application: uniquely matched records can be saved while unmatched schedule rows remain visibly unassigned.
  - Deployed as `/home/ubuntu/deployments/csaa-room3-weekend-20261122-v3`; backup stored at `/home/ubuntu/backups/room3-weekend-20261122-20261122-061040`.
  - The controlled import created 54 weekend/history assignments and refreshed 47 existing assignments, for 101 assignment-history records total.
  - Post-deployment audit found six active/future records still intentionally unassigned: Johnny-J2017 (Fri 18:00-19:00), Lucas-C2012 (Tue 16:00-17:00), Winston-L2016 (Wed 18:00-19:00), Andres-W2016 (Sun 09:00-10:00), Anderson-L2015 (Sun 13:00-14:00), and Joshua-Z2015 (Sun 15:00-16:00).
  - The latest school list places Anderson-L2015 and Andres-W2016 on Saturday 15:00-16:00, but their current active AWS enrollments remain on Sunday. No permanent course move was inferred or applied.

## 2026-06-25

- Updated the requirements/design documents for the latest Schedule redesign and course adjustment rules:
  - Daily room-based Schedule operations view.
  - Announcement, teacher, room color, date rail, and capacity display rules.
  - Student note, internal comment, and future performance record separation.
  - One-day manual adjustment rules, including sick leave and lesson deduction behavior.
  - Permanent course change rules using effective date, order split, validation, and revert.
  - Class detail date-filtering and student classification consistency.
  - Parent-side synchronization expectations for child, order, class, leave, and reschedule information.
  - Demo data and future user manual outline.

## 2026-05-15

- Added a separate parent mobile web app entry:
  - `/index/mobile`
  - `/mobile` redirects to `/index/mobile`
- Changed parent login redirect behavior:
  - login from mobile returns to `/index/mobile`
  - default web login still returns to the parent web portal
- Built mobile Home v1 around the registered parent workflow:
  - selected child appears first
  - `Next class` shows the selected child's next scheduled class
  - `Current classes` shows active classes with schedule and term start/end dates
  - `Action needed` highlights pending payment and paid orders waiting for admin scheduling
- Kept mobile navigation inside the mobile page for now:
  - Home
  - Book
  - Reschedule
  - Orders
  - Kids
- Added mobile in-page placeholder sections for class detail, trial package, orders, and reschedule.
- Refined mobile visual style with a lighter parent-facing palette.
- Improved local backend startup script to set the backend working directory and local dependency path.
- Updated local backend startup to prefer the bundled compatible Python runtime before falling back to system Python.
- Documented the current AWS Lightsail demo IP: `35.183.120.34`.

Verification:

- `npm run build` passes in `frontend/`.
- `/index/mobile` returns HTTP 200 locally.

## 2026-05-12

- Changed local startup to a single `8000` workflow:
  - Django now serves the built Vue frontend and API together.
  - Local app entry is `http://127.0.0.1:8000/admin/schedule`.
  - `8080` is no longer the default local workflow.
- Improved parent and admin order/class logic:
  - Parent order cards now show class day, time, and room.
  - Paid orders reserve capacity.
  - Only scheduled orders appear on the admin schedule and admin lesson student list.
  - Admin lesson detail no longer shows the parent-side `Order Now` button.
- Improved admin student list:
  - Main table focuses on student name, age, and active class schedule.
  - Detailed parent/phone/term information is available from `View Detail`.
- Documented the parent booking flow:
  - browse course
  - choose child
  - create pending order
  - mark paid
  - schedule student
  - reflect capacity/full status

## 2026-05-08

- Refined the admin Schedule grid.
  - Course rows now use compact fixed-height formatting for busy time slots.
  - Course colors are assigned consistently by course.
  - Student summaries truncate in the grid, with a hover dropdown showing one student per line.
  - Added a sticky weekday header while scrolling.
  - Highlighted the 12:00-13:00 lunch slot as a compact separator row.
  - Added a `FULL` badge when the scheduled student count reaches room capacity.
- Improved Schedule and Lesson student consistency.
  - Lesson detail now reads normal students from paid/scheduled orders, matching the Schedule grid.
  - Lesson detail student count now reflects paid/scheduled orders.
- Improved Time management.
  - Time periods are returned in start-time order.
  - Local test data was filled out from 9:00-10:00 through 19:00-20:00.
- Updated admin Schedule behavior.
  - Changed Week view to a time-grid layout from 9:00 to 20:00.
  - Added explicit `lesson_id` and `thing_id` fields for stable Schedule links.
  - Schedule cards now use order and term dates for student display instead of stale lesson student lists.
  - Course cards remain visible even when there are no active students for the current week.
  - Fixed Schedule-to-Lesson navigation to use the current Vue route instead of opening a direct URL.
- Improved lesson detail loading.
  - Lesson detail now reloads when route query parameters change.
  - Prevented detail API calls when the current route is not a lesson page.
- Improved order and settlement flow.
  - Settlement now calculates lesson count and total even when a term has no fixed price.
  - Parent order tabs now separate `Paid`, `Scheduled`, and `Done`.
  - Admin order action text is clearer: `Mark done`.
- Improved the admin Schedule page.
  - Default view is now Week.
  - Removed the Year view for now because its behavior needs more design work.
  - Kept Month as the secondary view.
  - Changed Schedule controls and labels to English.
- Fixed admin Lesson detail text.
  - Changed `Avaliable` to `Available`.
  - Changed student tabs to full English labels:
    - `Normal Students`
    - `Rescheduled Students`
    - `Trial Students`
    - `Absent Students`
- Restored `frontend/build/` because it contains Vite source configuration required by the frontend build.

Verification:

- `npm run build` passes in `frontend/`.
