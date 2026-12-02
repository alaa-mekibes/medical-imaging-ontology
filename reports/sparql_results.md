# SPARQL query results

These results are produced offline with `python scripts/run_sparql.py`. The graph combines
[`MedicalImagingCenter.rdf`](../ontologies/MedicalImagingCenter.rdf) and
[`alignments.ttl`](../ontologies/alignments.ttl). The queries are defined in
[`queries.sparql`](../sparql/queries.sparql).

## patients_appointments

7 row(s) returned.

| lastName | firstName | date |
|---|---|---|
| Benali | Amine | 2025-06-15T09:30:00 |
| Khelifi | Sara | 2025-06-16T10:00:00 |
| Haddad | Youssef | 2025-06-20T14:00:00 |
| Bouchema | Inès | 2025-06-21T11:30:00 |
| Brahimi | Karim | 2025-06-10T08:00:00 |
| Chaïb | Nadia | 2025-06-23T15:00:00 |
| Dahmani | Rachid | 2025-06-24T16:00:00 |

## exams_machines

10 row(s) returned.

| exam | price | machine |
|---|---|---|
| CTScan001 | 3500.00 | CTScanner001 |
| CTScan002 | 3700.00 | CTScanner001 |
| MRI001 | 4500.00 | MRIMachine001 |
| MRI002 | 4800.00 | MRIMachine001 |
| MRI003 | 4600.00 | MRIMachine001 |
| Mammography001 | 2800.00 | MammographyUnit001 |
| Ultrasound001 | 2500.00 | UltrasoundMachine001 |
| Ultrasound002 | 2700.00 | UltrasoundMachine001 |
| XRay001 | 1500.00 | XRayMachine001 |
| XRay002 | 1600.00 | XRayMachine001 |

## exam_counts

5 row(s) returned.
Total exams counted: **10**.

| type | count |
|---|---|
| CTScan | 2 |
| MRI | 3 |
| Mammography | 1 |
| Ultrasound | 2 |
| XRay | 2 |

## invoices_payments

2 row(s) returned.

| number | status | amount |
|---|---|---|
| FAC-2025-001 | Paid | 4500.00 |
| FAC-2025-002 | Pending | 4800.00 |

## wikidata_alignments

8 row(s) returned.

| class | target |
|---|---|
| CTScan | http://www.wikidata.org/entity/Q32566 |
| Doctor | http://www.wikidata.org/entity/Q39631 |
| MRI | http://www.wikidata.org/entity/Q161238 |
| Mammography | http://www.wikidata.org/entity/Q324634 |
| Patient | http://www.wikidata.org/entity/Q181600 |
| Radiologist | http://www.wikidata.org/entity/Q18245236 |
| Ultrasound | http://www.wikidata.org/entity/Q234904 |
| XRay | http://www.wikidata.org/entity/Q3610264 |

