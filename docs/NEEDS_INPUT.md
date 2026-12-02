# HR Document Center approval inputs

The Employee Application Form is the only approved HR document master in the
repository. It is the only enabled document type. The following 16 types
remain disabled until their approved masters and mappings are supplied.

For **each** type below, supply:

1. The final approved DOCX master with final wording, page layout, branding,
   and version.
2. An explicit field map from trusted employee/company/document data to the
   master’s exact table-cell or content-control locations.
3. The required and optional fields defined by that master, including the
   authoritative source and validation for each field.
4. The exact signature, approval, and handwritten areas, identifying which
   locations must remain blank.

| Document type | Provisional inventory filename | Master | Field map | Required fields | Signature layout |
|---|---|---|---|---|---|
| Appointment Letter | `Appointment_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Offer Letter | `Offer_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Employment Contract | `Employment_Contract.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Salary Certificate | `Salary_Certificate.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Experience Certificate | `Experience_Certificate.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| NOC Certificate | `NOC_Certificate.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Leave Approval Letter | `Leave_Approval_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Promotion Letter | `Promotion_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Increment Letter | `Increment_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Transfer Letter | `Transfer_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Warning Letter | `Warning_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Show Cause Notice | `Show_Cause_Notice.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Termination Letter | `Termination_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Resignation Acceptance Letter | `Resignation_Acceptance_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Relieving Letter | `Relieving_Letter.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |
| Clearance Form | `Clearance_Form.docx` | Approved final DOCX | Master-specific source-to-location map | Master-defined required/optional fields and validation | Master-defined signature, approval, and blank areas |

The listed filenames are provisional conventions from
`docs/hr_template_inventory.md`; supply the final filename with each master.
No placeholder wording, runtime-generated template, or inferred field map is
used for pending types.
