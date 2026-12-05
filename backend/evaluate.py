"""Reproducible NLP cross-validation and non-overlapping holdout benchmark."""
import json
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import make_pipeline

from backend.app.intelligence import TRAINING, analyze, diagnose

# Distinct holdout test sentences phrased differently from TRAINING examples
HOLDOUT_CASES = [
    ('Applicant has not provided required supporting documents', 'missing_info'),
    ('Required certificate absent from application', 'missing_info'),
    ('Citizen forgot to enclose pan card and domicile record', 'missing_info'),
    ('No utility bill or rental proof attached to dossier', 'missing_info'),
    ('Petitioner must furnish certified marriage registration copy', 'missing_info'),
    ('Pending clearance from Finance department', 'cross_dept_dependency'),
    ('Revenue department response awaited', 'cross_dept_dependency'),
    ('Waiting for engineering wing cost estimate from Public Works', 'cross_dept_dependency'),
    ('Treasury wing budget concurrence has not arrived yet', 'cross_dept_dependency'),
    ('Inter-office reply from Revenue circle pending', 'cross_dept_dependency'),
    ('Identity verification and scrutiny pending', 'verification_pending'),
    ('Field inspection is still under checking', 'verification_pending'),
    ('Dealing clerk checking land parcel records in archive', 'verification_pending'),
    ('Junior engineer scheduled spot measurement visit tomorrow', 'verification_pending'),
    ('Authenticity of uploaded certificate under review', 'verification_pending'),
    ('Awaiting officer signature for final approval', 'delayed_approval'),
    ('Final authorization not signed by approving authority', 'delayed_approval'),
    ('Order sheet placed on section officer table for sign off', 'delayed_approval'),
    ('Competent authority unavailable to sanction disbursement', 'delayed_approval'),
    ('Draft sanction ready pending final administrative nod', 'delayed_approval'),
    ('', 'unclassified'),
    ('zqxwv 123', 'unclassified'),
    ('Standard file intake completed smoothly without issue', 'unclassified'),
    ('General inquiry logged for archival reference', 'unclassified'),
]

train_texts = [t for group in TRAINING.values() for t in group]
train_labels = [k for k, v in TRAINING.items() for _ in v]
cv_pipeline = make_pipeline(
    TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
    LogisticRegression(C=8, max_iter=1000, random_state=42),
)
cv_scores = cross_val_score(
    cv_pipeline,
    train_texts,
    train_labels,
    cv=StratifiedKFold(n_splits=5, shuffle=True, random_state=42),
    scoring='f1_macro',
)

frame = pd.DataFrame(HOLDOUT_CASES, columns=['remark', 'expected'])
frame['predicted'] = frame.remark.map(lambda t: diagnose(t)[0])
frame['correct'] = frame.expected == frame.predicted

sla = SimpleNamespace(max_hours=100, warning_hours=80)
results = []
start = time.perf_counter()
for hours in [0, 10, 40, 79, 81, 90, 101, 150, 200]:
    f = SimpleNamespace(
        entered_at=(datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat(),
        stage='Verification',
        status='Active',
        impact='Normal',
    )
    result = analyze(f, 'Missing supporting document', sla)
    expected = 'Breached' if hours >= 100 else 'At risk' if hours >= 80 else 'On track'
    results.append({
        'hours': hours,
        'expected': expected,
        'predicted': result['status'],
        'score': result['priority_score'],
    })
elapsed = (time.perf_counter() - start) * 1000
negative = [r for r in results if r['expected'] == 'On track']

report = {
    'dataset': f'{len(train_texts)} training utterances across 5 classes evaluated via 5-fold stratified CV + {len(HOLDOUT_CASES)} distinct holdout cases',
    'cv_5fold_macro_f1_mean': round(float(cv_scores.mean()), 4),
    'cv_5fold_macro_f1_std': round(float(cv_scores.std()), 4),
    'holdout_classification_accuracy': round(float(frame.correct.mean()), 4),
    'nlp_cases': frame.to_dict(orient='records'),
    'detection_accuracy': sum(r['expected'] == r['predicted'] for r in results) / len(results),
    'false_alert_rate': sum(r['predicted'] != 'On track' for r in negative) / len(negative),
    'mean_analysis_ms': round(elapsed / len(results), 3),
    'priority_monotonic_for_fixed_impact_stage': all(
        results[i]['score'] <= results[i + 1]['score'] for i in range(len(results) - 1)
    ),
    'duration_cases': results,
}
Path('docs/evaluation.json').write_text(json.dumps(report, indent=2))
print(json.dumps({k: v for k, v in report.items() if k not in ['nlp_cases', 'duration_cases']}, indent=2))
