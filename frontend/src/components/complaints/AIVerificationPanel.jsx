import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  CopyCheck,
  Image as ImageIcon,
  Info,
  ShieldAlert,
  ShieldCheck,
} from 'lucide-react';
import { formatDateTime } from '../../utils/formatters';
import { AuthImage } from '../common/AuthImage';

export function AIVerificationPanel({ verification, imageUrl, title }) {
  if (!verification) {
    return (
      <div className="bg-slate-50 border border-slate-200 rounded-card p-6 text-sm text-slate-500">
        No AI verification record is attached to this complaint yet.
      </div>
    );
  }

  const details = verification.analysis_details || {};
  const imageInfo = details.image || {};
  const nlpInfo = details.nlp || {};
  const clipInfo = details.clip || {};
  const dupInfo = details.duplicate || {};
  const notes = details.summary_notes || [];

  const confidencePct = verification.confidence_percent ?? Math.round((verification.confidence_score || 0) * 100);
  const imgQualityPct =
    verification.image_quality_score != null
      ? Math.round(verification.image_quality_score * 100)
      : null;

  return (
    <div className="space-y-6">
      {/* Verdict banner */}
      <div
        className={`rounded-card border p-5 sm:p-6 flex flex-col sm:flex-row sm:items-center gap-4 ${
          verification.is_verified
            ? 'bg-emerald-50 border-emerald-200'
            : 'bg-amber-50 border-amber-200'
        }`}
      >
        <div
          className={`w-12 h-12 rounded-2xl flex items-center justify-center shrink-0 ${
            verification.is_verified ? 'bg-emerald-600 text-white' : 'bg-amber-500 text-white'
          }`}
        >
          {verification.is_verified ? (
            <ShieldCheck className="w-7 h-7" />
          ) : (
            <ShieldAlert className="w-7 h-7" />
          )}
        </div>
        <div className="flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <h3 className="font-heading text-xl font-bold text-navy">
              {verification.is_verified ? 'AI Verified Complaint' : 'Flagged for Human Review'}
            </h3>
            <span className="text-xs font-semibold px-2.5 py-0.5 rounded-full bg-white border border-slate-200 text-slate-700">
              Engine: {verification.engine_mode}
            </span>
          </div>
          <p className="text-sm text-slate-700 mt-1">
            {verification.is_verified
              ? 'Automated quality, text classification, and duplicate checks passed.'
              : 'One or more verification signals require inspection by municipal staff.'}
          </p>
        </div>
        <div className="text-left sm:text-right shrink-0">
          <div className="text-xs uppercase font-semibold text-slate-500">Confidence</div>
          <div
            className={`font-heading text-3xl font-extrabold ${
              verification.is_verified ? 'text-emerald-700' : 'text-amber-700'
            }`}
          >
            {confidencePct}%
          </div>
        </div>
      </div>

      {/* Main grid */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Image Analysis */}
        <div className="lg:col-span-5 bg-white rounded-card border border-civic-border shadow-card p-5 space-y-4">
          <div className="flex items-center gap-2 text-navy font-heading font-semibold">
            <ImageIcon className="w-5 h-5 text-civic-teal" />
            Image Evidence & Analysis
          </div>
          {imageUrl ? (
            <div className="rounded-xl overflow-hidden bg-slate-100 border border-slate-200">
              <AuthImage
                src={imageUrl}
                alt={title || 'Complaint evidence'}
                className="w-full max-h-64 object-contain mx-auto"
              />
            </div>
          ) : (
            <div className="rounded-xl bg-slate-50 border border-dashed border-slate-300 p-6 text-center text-sm text-slate-500">
              No photograph was attached to this complaint.
            </div>
          )}

          <div className="space-y-2 text-sm">
            <div className="flex justify-between">
              <span className="text-slate-500">Image Quality Score</span>
              <span className="font-semibold text-navy">
                {imgQualityPct != null ? `${imgQualityPct}%` : 'N/A'}
              </span>
            </div>
            {imageInfo.width > 0 && (
              <div className="flex justify-between">
                <span className="text-slate-500">Resolution</span>
                <span className="font-medium text-slate-700">{imageInfo.width} × {imageInfo.height} px</span>
              </div>
            )}
            {imageInfo.brightness != null && (
              <div className="flex justify-between">
                <span className="text-slate-500">Brightness / Sharpness</span>
                <span className="font-medium text-slate-700">
                  {imageInfo.brightness} / {imageInfo.sharpness}
                </span>
              </div>
            )}
            {imageInfo.hash_backend && (
              <div className="flex justify-between">
                <span className="text-slate-500">Duplicate Hash Engine</span>
                <span className="font-mono text-xs text-slate-600">{imageInfo.hash_backend}</span>
              </div>
            )}
          </div>

          {/* Honest CLIP status */}
          <div
            className={`rounded-xl border p-3 text-xs ${
              clipInfo.available
                ? 'bg-purple-50 border-purple-200 text-purple-900'
                : 'bg-slate-50 border-slate-200 text-slate-600'
            }`}
          >
            <div className="font-semibold flex items-center gap-1.5 mb-0.5">
              <Info className="w-3.5 h-3.5" />
              CLIP Vision Model ({clipInfo.model_id || 'openai/clip-vit-base-patch32'})
            </div>
            {clipInfo.available ? (
              <p>
                Active — Predicted <strong>{verification.clip_predicted_category}</strong> (
                {Math.round((verification.clip_confidence || 0) * 100)}% confidence).
              </p>
            ) : (
              <p>
                Not operational in this runtime: {clipInfo.reason || 'Disabled or dependencies unavailable.'}
              </p>
            )}
          </div>
        </div>

        {/* NLP, Duplicate & Score Breakdown */}
        <div className="lg:col-span-7 bg-white rounded-card border border-civic-border shadow-card p-5 space-y-5">
          <div className="flex items-center gap-2 text-navy font-heading font-semibold">
            <Brain className="w-5 h-5 text-civic-purple" />
            AI Classification & Duplicate Check
          </div>

          {/* Confidence Bar */}
          <div>
            <div className="flex justify-between text-sm mb-1.5">
              <span className="font-medium text-slate-600">Composite Confidence Score</span>
              <span className="font-heading font-bold text-navy">{confidencePct}%</span>
            </div>
            <div className="w-full h-3 rounded-full bg-slate-100 overflow-hidden">
              <div
                className={`h-full rounded-full transition-all duration-500 ${
                  confidencePct >= 65 ? 'bg-gradient-to-r from-civic-teal to-civic-cyan' : 'bg-amber-500'
                }`}
                style={{ width: `${Math.min(100, Math.max(0, confidencePct))}%` }}
              />
            </div>
          </div>

          {/* Signal Rows */}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="text-xs text-slate-500 mb-1">NLP Predicted Category</div>
              <div className="font-semibold text-navy">
                {verification.nlp_predicted_category || 'N/A'}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                Model: <span className="font-mono">{nlpInfo.backend || 'N/A'}</span>
                {verification.nlp_confidence != null && (
                  <> · {Math.round(verification.nlp_confidence * 100)}%</>
                )}
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="text-xs text-slate-500 mb-1">Detected Category</div>
              <div className="font-semibold text-navy">{verification.detected_category || 'N/A'}</div>
              <div className="text-xs text-slate-500 mt-1">
                Suggested Priority:{' '}
                <span className="font-semibold capitalize text-navy">
                  {verification.suggested_priority || 'medium'}
                </span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="text-xs text-slate-500 mb-1">Duplicate Check</div>
              <div className={`font-semibold flex items-center gap-1.5 ${verification.is_duplicate ? 'text-red-600' : 'text-emerald-700'}`}>
                {verification.is_duplicate ? (
                  <>
                    <AlertTriangle className="w-4 h-4" />
                    Duplicate Warning
                  </>
                ) : (
                  <>
                    <CopyCheck className="w-4 h-4" />
                    No Duplicates Found
                  </>
                )}
              </div>
              {verification.is_duplicate && verification.duplicate_of_tracking_code && (
                <div className="text-xs text-red-700 mt-1">
                  Matches <strong>{verification.duplicate_of_tracking_code}</strong> (score:{' '}
                  {Math.round((verification.duplicate_score || 0) * 100)}%)
                </div>
              )}
              {!verification.is_duplicate && dupInfo.signals?.distance_meters != null && (
                <div className="text-xs text-slate-500 mt-1">
                  Nearest report: {dupInfo.signals.distance_meters} m away
                </div>
              )}
            </div>

            <div className="rounded-xl border border-slate-200 p-3.5">
              <div className="text-xs text-slate-500 mb-1">Text / Image Consistency</div>
              <div className={`font-semibold flex items-center gap-1.5 ${verification.text_image_match ? 'text-emerald-700' : 'text-amber-700'}`}>
                {verification.text_image_match ? (
                  <>
                    <CheckCircle2 className="w-4 h-4" />
                    Consistent Signals
                  </>
                ) : (
                  <>
                    <AlertTriangle className="w-4 h-4" />
                    Needs Review
                  </>
                )}
              </div>
              <div className="text-xs text-slate-500 mt-1">
                Checked: {formatDateTime(verification.verified_at)}
              </div>
            </div>
          </div>

          {/* Human-review reasons / summary notes */}
          <div className="rounded-xl bg-civic-purple-light/60 border border-purple-200 p-4">
            <div className="text-xs font-semibold uppercase tracking-wide text-civic-purple mb-2">
              {verification.is_verified ? 'Verification Notes' : 'Human-Review Reasons'}
            </div>
            {notes.length > 0 ? (
              <ul className="space-y-1 text-sm text-slate-800 list-disc list-inside">
                {notes.map((n, idx) => (
                  <li key={idx}>{n}</li>
                ))}
              </ul>
            ) : (
              <p className="text-sm text-slate-700">No issues flagged during analysis.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
