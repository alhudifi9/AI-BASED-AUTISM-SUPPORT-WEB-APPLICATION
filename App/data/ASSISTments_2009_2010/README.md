# ASSISTments 2009-2010 Skill-Builder Data (real student answers)

| | |
|---|---|
| Source | ASSISTments, 2009-2010 skill-builder data, corrected version (duplicates removed) |
| Official page (cite this URL) | https://sites.google.com/site/assistmentsdata/home/2009-2010-assistment-data/skill-builder-data-2009-2010 |
| Paper to cite | Feng, M., Heffernan, N. T., & Koedinger, K. R. (2009). Addressing the assessment challenge with an online system that tutors as it assesses. User Modeling and User-Adapted Interaction, 19(3), 243-266. |
| Raw file | `skill_builder_data_corrected.csv` (346,860 rows, 4,217 students, 26,688 problems, 101 skills); not included in this folder, download it from the official page |
| Prepared file | `prepared_attempts.csv` made by `tools/prepare_real_data.py` (251,090 answers, 4,151 students) |
| Downloaded | 5 November 2026 |

## Terms of use (summary of the ASSISTments terms page)
- Acknowledge the ASSISTments TestBed in any publication (done in the report, Section 6.3).
- Never try to identify a student; the data contain only anonymous numeric ids.
- **Do not pass the raw file on to other people.** For submission, give the download link above and the
  preparation script instead of the file; anyone can recreate `prepared_attempts.csv` in a few seconds.
- Data and algorithms used in a publication should be public (the full source code is in this project folder).

## How it is used
These are real answers of school students in an online mathematics tutor, not of autistic learners. They are
used to train and evaluate the recommendation model on real learning behavior (correct answers, response
times, hints, practice over time), which is the same kind of data the application records for each learner.
