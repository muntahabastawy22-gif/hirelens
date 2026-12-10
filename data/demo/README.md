# Demo pack (fictional CVs and job postings)

All people, emails (`@example.com`), phone numbers and most company names are **made up** for testing HireLens.
These CVs were NOT used to build or evaluate the model, so they are a fair "never seen before" test. Safe to put on GitHub.

## How to use it in a pitch (like a real HR user)
1. Type the **job title** (e.g. "Primary Teacher").
2. Job description: **paste** the text from a `job_*.txt` file, OR upload the file in
   "Or upload the job description" (the `.txt`, or the PDF from `job_pdfs/`).
3. Candidate CVs: upload **`all_demo_cvs.zip`** (all 19 CVs in one file), or select the PDFs in this folder.
4. Click **Rank candidates**. Then "New job" and try another job with the **same CVs**: a different person comes first.

Shortcut: screen 1 -> "Or try a ready-made demo" does steps 1-3 for you.

## CVs (19)
| File | Profile |
|---|---|
| `01_amina_uwase_senior_accountant.pdf` | Senior accountant, ~8.8 years, ACCA, QuickBooks, PAYE |
| `02_jean_claude_niyonzima_accountant.pdf` | Accountant, ~3.6 years, Xero, no QuickBooks |
| `03_diane_mukamana_accounting_graduate.pdf` | Fresh ULK graduate, 3-month internship |
| `04_eric_habimana_internal_auditor.pdf` | Internal auditor, MBA |
| `05_patrick_mugisha_it_support.pdf` | IT support, CCNA, CompTIA |
| `06_grace_uwimana_web_developer.pdf` | Junior web developer |
| `07_claudine_ingabire_nurse.pdf` | Registered nurse, 7 years |
| `08_samuel_nkurunziza_chef.pdf` | Head chef, 6 years |
| `09_kevin_mutabazi_SCANNED.pdf` | A scanned (image-only) CV: **skipped with a warning** |
| `10_olivier_hakizimana_ai_style_accountant.pdf` | Accountant written in AI style: **AI-writing signals = Many** |
| `11_alice_mutoni_primary_teacher.pdf` | Primary teacher, 6 years, REB teaching certification |
| `12_emmanuel_nshimiyimana_math_teacher.pdf` | Secondary maths teacher, 3 years |
| `13_sandrine_uwamahoro_hr_officer.pdf` | HR officer, 5 years |
| `14_david_kayitare_hr_assistant.pdf` | HR assistant, 1 year |
| `15_josiane_umutoni_graphic_designer.pdf` | Graphic designer, Adobe + Figma |
| `16_fabrice_iradukunda_sales_representative.pdf` | B2B sales, Salesforce |
| `17_aline_keza_social_media_marketer.pdf` | Social media marketer, Facebook Ads, SEO |
| `18_yves_ndayisaba_hotel_receptionist.pdf` | Hotel receptionist (fits none of the jobs: a "distractor") |
| `19_ange_uwera_data_analyst.pdf` | Data analyst, SQL, Python, Power BI |

## Job postings (10): `job_*.txt`, and the same as PDF in `job_pdfs/`
Accountant, IT Support, Primary Teacher, HR Officer, Graphic Designer, Sales Representative, Social Media Marketer,
Registered Nurse, Chef, Data Analyst (all in Kigali).

## Result when tested (9 Dec 2026, all 18 readable CVs, job read from the PDF)
| Job | Top 3 |
|---|---|
| Accountant | Jean Claude, Amina, Olivier |
| Chef | Samuel, Eric, David |
| Data Analyst | Ange, Patrick, David |
| Graphic Designer | Josiane, Aline, Samuel |
| HR Officer | Sandrine, David, Jean Claude |
| IT Support | Patrick, Fabrice, Sandrine |
| Primary Teacher | Alice, Emmanuel, David |
| Registered Nurse | Claudine, Sandrine, David |
| Sales Representative | Fabrice, David, Sandrine |
| Social Media Marketer | Aline, Josiane, Fabrice |

The right person is **1st for all 10 jobs**, and close jobs come 2nd (HR assistant for HR, graphic designer for
social media, maths teacher for primary teacher). For jobs with only one matching CV, places 2-3 are "best of the
rest", which is why their Fit numbers are low.

Word-matching limits you can show honestly: "daily **sales**" in Jean Claude's CV counts the skill Sales, and
"Ubumwe **Audit** Partners" (a company name) counts Auditing for Diane.

`all_demo_cvs.zip` contains every CV above (including the scanned one, to show the warning).
