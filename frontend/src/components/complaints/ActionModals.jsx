import { useEffect, useState } from 'react';
import { AlertTriangle, Sparkles, Upload, X } from 'lucide-react';
import { COMPLAINT_STATUSES, PRIORITY_OPTIONS } from '../../utils/constants';
import { platformService } from '../../services/platformService';
import { AuthImage } from '../common/AuthImage';

export function AssignDepartmentModal({
  complaint,
  departments,
  staffList = [],
  onClose,
  onSubmit,
  submitting,
}) {
  const [departmentId, setDepartmentId] = useState(
    complaint?.department_id || departments?.[0]?.id || ''
  );
  const [assignedOfficerId, setAssignedOfficerId] = useState(
    complaint?.assigned_officer_id || ''
  );
  const [priority, setPriority] = useState(complaint?.priority || 'medium');
  const [note, setNote] = useState('');
  const [recData, setRecData] = useState(null);

  useEffect(() => {
    setDepartmentId(complaint?.department_id || departments?.[0]?.id || '');
    setAssignedOfficerId(complaint?.assigned_officer_id || '');
    setPriority(complaint?.priority || 'medium');
    setNote('');
    setRecData(null);

    if (!complaint?.id) return undefined;
    let active = true;
    platformService
      .getRecommendedOfficers(complaint.id)
      .then((res) => {
        if (!active) return;
        setRecData(res);
        if (!complaint.department_id && res.preferred_department_id) {
          setDepartmentId(res.preferred_department_id);
        }
      })
      .catch(() => {});
    return () => {
      active = false;
    };
  }, [complaint, departments]);

  if (!complaint) return null;

  const eligibleStaff = staffList.filter(
    (s) =>
      s.is_active &&
      (!departmentId ||
        s.department_id === null ||
        String(s.department_id) === String(departmentId))
  );

  const handleDepartmentChange = (newDeptId) => {
    setDepartmentId(newDeptId);
    if (assignedOfficerId) {
      const stillValid = staffList.some(
        (s) =>
          String(s.id) === String(assignedOfficerId) &&
          s.is_active &&
          (s.department_id === null || String(s.department_id) === String(newDeptId))
      );
      if (!stillValid) setAssignedOfficerId('');
    }
  };

  const applyRecommendation = (rec) => {
    if (rec.department_id) setDepartmentId(rec.department_id);
    setAssignedOfficerId(rec.officer_id);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit({
      department_id: Number(departmentId),
      assigned_officer_id: assignedOfficerId ? Number(assignedOfficerId) : null,
      priority,
      note,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-lg w-full max-h-[92vh] flex flex-col overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-navy text-white flex items-center justify-between shrink-0">
          <div>
            <h3 className="font-heading font-bold text-base">Assign Department & Staff</h3>
            <p className="text-xs text-slate-300">{complaint.tracking_code}</p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4 overflow-y-auto">
          <div className="flex gap-3 p-3 rounded-xl bg-slate-50 border border-slate-200">
            {complaint.image_url && (
              <AuthImage
                src={complaint.image_url}
                alt={complaint.title}
                className="w-16 h-16 rounded-lg object-cover shrink-0 border border-slate-200"
              />
            )}
            <div className="min-w-0">
              <div className="font-semibold text-sm text-navy truncate">{complaint.title}</div>
              <div className="text-xs text-slate-500 mt-0.5">{complaint.category}</div>
              {complaint.address_label && (
                <div className="text-xs text-slate-500 truncate mt-0.5">{complaint.address_label}</div>
              )}
            </div>
          </div>

          {/* Rule-based Smart Officer Recommendations */}
          {recData?.recommendations?.length > 0 && (
            <div className="rounded-xl bg-purple-50/70 border border-purple-200 p-3 space-y-2">
              <div className="flex items-center justify-between gap-2">
                <span className="inline-flex items-center gap-1.5 text-xs font-bold text-civic-purple">
                  <Sparkles className="w-3.5 h-3.5" />
                  Smart Officer Suggestions
                </span>
                <span className="text-[10px] text-purple-700 font-medium">
                  Rule-based ranking
                </span>
              </div>
              <div className="space-y-1.5">
                {recData.recommendations.slice(0, 3).map((rec) => (
                  <button
                    key={rec.officer_id}
                    type="button"
                    onClick={() => applyRecommendation(rec)}
                    className={`w-full text-left px-3 py-2 rounded-lg border text-xs transition-colors ${
                      String(assignedOfficerId) === String(rec.officer_id)
                        ? 'bg-white border-civic-purple ring-1 ring-civic-purple/30'
                        : 'bg-white/80 border-purple-100 hover:border-purple-300'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-navy">{rec.full_name}</span>
                      <span className="font-bold text-civic-purple">{rec.recommendation_score}% fit</span>
                    </div>
                    <div className="text-[10px] text-slate-500 mt-0.5">
                      {rec.department_name} · {rec.active_workload} active
                    </div>
                  </button>
                ))}
              </div>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Select Department</label>
            <select
              required
              value={departmentId}
              onChange={(e) => handleDepartmentChange(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              <option value="">Choose a department</option>
              {departments.filter((d) => d.is_active).map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">
              Assign Staff Member (Optional)
            </label>
            <select
              value={assignedOfficerId}
              onChange={(e) => setAssignedOfficerId(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              <option value="">Any active officer in department</option>
              {eligibleStaff.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.full_name}
                  {s.designation ? ` — ${s.designation}` : ''}
                  {s.department_name ? '' : ' (All Depts)'}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Priority</label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              {PRIORITY_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Assignment Note (Optional)</label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Add instructions for the assigned team..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting || !departmentId}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
            >
              {submitting ? 'Assigning...' : 'Assign'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function StatusUpdateModal({ complaint, onClose, onSubmit, submitting }) {
  const [status, setStatus] = useState(complaint?.status || 'in_progress');
  const [note, setNote] = useState('');
  const [inspectionNotes, setInspectionNotes] = useState(complaint?.inspection_notes || '');
  const [resolutionNotes, setResolutionNotes] = useState(complaint?.resolution_notes || '');
  const [resolutionFiles, setResolutionFiles] = useState([]);
  const [previews, setPreviews] = useState([]);
  const [fileError, setFileError] = useState('');

  useEffect(() => {
    setStatus(complaint?.status || 'in_progress');
    setNote('');
    setInspectionNotes(complaint?.inspection_notes || '');
    setResolutionNotes(complaint?.resolution_notes || '');
    setResolutionFiles([]);
    setPreviews([]);
    setFileError('');
  }, [complaint]);

  useEffect(() => {
    return () => {
      previews.forEach((p) => URL.revokeObjectURL(p.url));
    };
  }, [previews]);

  if (!complaint) return null;

  const handleFileChange = (e) => {
    const incoming = Array.from(e.target.files || []);
    if (incoming.length === 0) return;
    setFileError('');
    const valid = [];
    const newPreviews = [];
    for (const file of incoming) {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
        setFileError('Only JPG, PNG, or WEBP photographs are allowed.');
        continue;
      }
      if (file.size > 10 * 1024 * 1024) {
        setFileError(`${file.name} exceeds 10 MB.`);
        continue;
      }
      valid.push(file);
      newPreviews.push({ name: file.name, url: URL.createObjectURL(file) });
    }
    if (resolutionFiles.length + valid.length > 5) {
      setFileError('Maximum 5 resolution photographs per update.');
      return;
    }
    setResolutionFiles((prev) => [...prev, ...valid]);
    setPreviews((prev) => [...prev, ...newPreviews]);
  };

  const removeFile = (idx) => {
    URL.revokeObjectURL(previews[idx].url);
    setResolutionFiles((prev) => prev.filter((_, i) => i !== idx));
    setPreviews((prev) => prev.filter((_, i) => i !== idx));
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    onSubmit(
      {
        status,
        note,
        inspection_notes: inspectionNotes,
        resolution_notes: resolutionNotes,
      },
      resolutionFiles
    );
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-lg w-full max-h-[92vh] overflow-hidden border border-civic-border flex flex-col">
        <div className="px-6 py-4 bg-navy text-white flex items-center justify-between shrink-0">
          <div>
            <h3 className="font-heading font-bold text-base">Update Complaint Status</h3>
            <p className="text-xs text-slate-300">{complaint.tracking_code}</p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4 overflow-y-auto">
          <div className="text-sm font-semibold text-navy">{complaint.title}</div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">New Status</label>
            <select
              required
              value={status}
              onChange={(e) => setStatus(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              {COMPLAINT_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Inspection Notes</label>
            <textarea
              rows={2}
              value={inspectionNotes}
              onChange={(e) => setInspectionNotes(e.target.value)}
              placeholder="Record on-site inspection observations..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Work Remarks / Timeline Note</label>
            <textarea
              rows={2}
              value={note}
              onChange={(e) => setNote(e.target.value)}
              placeholder="Short update logged in the complaint timeline..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Resolution Details (Optional)</label>
            <textarea
              rows={2}
              value={resolutionNotes}
              onChange={(e) => setResolutionNotes(e.target.value)}
              placeholder="Final resolution summary shown to the citizen..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">
              Resolution Photographs (Up to 5{status === 'resolved' ? ' — recommended for citizen verification' : ', optional'})
            </label>
            {status === 'resolved' && resolutionFiles.length === 0 && !complaint.resolution_image_url && (
              <p className="text-[11px] text-amber-700 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 mb-2">
                Uploading after-work photo evidence helps citizens confirm and close this complaint transparently.
              </p>
            )}
            <label className="flex items-center justify-center gap-2 border-2 border-dashed border-slate-300 rounded-xl p-3.5 text-xs text-slate-600 cursor-pointer hover:border-civic-teal hover:bg-teal-50/40">
              <Upload className="w-4 h-4 text-civic-teal" />
              <span>Select JPG, PNG, or WEBP proof photos (max 10 MB each)</span>
              <input
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={handleFileChange}
                className="hidden"
              />
            </label>
            {previews.length > 0 && (
              <div className="grid grid-cols-3 gap-2 mt-2">
                {previews.map((p, idx) => (
                  <div key={p.url} className="relative rounded-lg border border-slate-200 p-1 bg-slate-50">
                    <button
                      type="button"
                      onClick={() => removeFile(idx)}
                      className="absolute top-1.5 right-1.5 w-5 h-5 rounded-full bg-navy/80 text-white flex items-center justify-center"
                      aria-label="Remove photo"
                    >
                      <X className="w-3 h-3" />
                    </button>
                    <img src={p.url} alt={p.name} className="h-20 w-full object-cover rounded" />
                  </div>
                ))}
              </div>
            )}
            {fileError && <p className="text-xs text-red-600 mt-1">{fileError}</p>}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
            >
              {submitting ? 'Saving...' : 'Save Status'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function WithdrawComplaintModal({ complaint, onClose, onConfirm, submitting }) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setReason('');
    setError('');
  }, [complaint]);

  if (!complaint) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    setError('');
    onConfirm(reason.trim());
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-md w-full overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-slate-800 text-white flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-amber-400" />
            <h3 className="font-heading font-bold text-base">Withdraw Complaint</h3>
          </div>
          <button type="button" onClick={onClose} className="text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div className="text-sm text-slate-700">
            Are you sure you want to withdraw <strong>#{complaint.tracking_code}</strong> ({complaint.title})?
            The original record and audit history will be preserved.
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">
              Reason for Withdrawal (Optional)
            </label>
            <textarea
              rows={3}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Optionally explain why you are withdrawing this complaint..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
            {error && <p className="text-xs text-red-600 mt-1">{error}</p>}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-red-600 hover:bg-red-700 disabled:opacity-50"
            >
              {submitting ? 'Withdrawing...' : 'Confirm Withdrawal'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ReopenComplaintModal({ complaint, onClose, onConfirm, submitting }) {
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setReason('');
    setError('');
  }, [complaint]);

  if (!complaint) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (reason.trim().length < 5) {
      setError('Please describe why the issue remains unresolved (min 5 characters).');
      return;
    }
    setError('');
    onConfirm(reason.trim());
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-md w-full overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-amber-600 text-white flex items-center justify-between">
          <div className="flex items-center gap-2">
            <AlertTriangle className="w-5 h-5" />
            <h3 className="font-heading font-bold text-base">Reopen Complaint</h3>
          </div>
          <button type="button" onClick={onClose} className="text-amber-100 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <p className="text-sm text-slate-700">
            Issue <strong>#{complaint.tracking_code}</strong> will be returned to <strong>In Progress</strong> and the responsible team will be notified.
          </p>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">
              What remains unresolved? <span className="text-red-500">*</span>
            </label>
            <textarea
              rows={3}
              required
              minLength={5}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Explain what still needs attention..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
            {error && <p className="text-xs text-red-600 mt-1">{error}</p>}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-amber-600 hover:bg-amber-700 disabled:opacity-50"
            >
              {submitting ? 'Reopening...' : 'Reopen Complaint'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function PriorityOverrideModal({ complaint, onClose, onConfirm, submitting }) {
  const [priority, setPriority] = useState(complaint?.priority || 'high');
  const [reason, setReason] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    setPriority(complaint?.priority || 'high');
    setReason('');
    setError('');
  }, [complaint]);

  if (!complaint) return null;

  const handleSubmit = (e) => {
    e.preventDefault();
    if (reason.trim().length < 5) {
      setError('A clear override reason (min 5 characters) is required for the audit log.');
      return;
    }
    setError('');
    onConfirm({ priority, reason: reason.trim() });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-md w-full overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-navy text-white flex items-center justify-between">
          <div>
            <h3 className="font-heading font-bold text-base">Override Priority</h3>
            <p className="text-xs text-slate-300">#{complaint.tracking_code}</p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          <div>
            <label className="block text-sm font-medium text-navy mb-1">New Priority Level</label>
            <select
              value={priority}
              onChange={(e) => setPriority(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              {PRIORITY_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </div>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">
              Override Reason (Audit Logged) <span className="text-red-500">*</span>
            </label>
            <textarea
              rows={3}
              required
              minLength={5}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              placeholder="Explain why the priority is being changed..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
            {error && <p className="text-xs text-red-600 mt-1">{error}</p>}
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
            >
              {submitting ? 'Saving...' : 'Save Override'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
