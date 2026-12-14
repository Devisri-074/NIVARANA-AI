import React, { useState } from 'react';
import { CheckCircle2, Database, Upload, X } from 'lucide-react';

const DATASETS = [
  { value: 'machine_status', label: 'machine_status.csv (machine_id, temperature, vibration, pressure, timestamp)' },
  { value: 'production_logs', label: 'production_logs.csv (production_id, machine_id, target_quantity, actual_quantity)' },
  { value: 'machines', label: 'machines.csv (machine_id, machine_name, production_line, machine_type)' },
  { value: 'maintenance_records', label: 'maintenance_records.csv (maintenance_id, machine_id, issue_type, maintenance_status)' },
  { value: 'material_inventory', label: 'material_inventory.csv (material_id, material_name, production_line, required_quantity, available_quantity)' },
  { value: 'quality_inspections', label: 'quality_inspections.csv (batch_id, machine_id, production_line, inspected_quantity, defective_quantity)' },
  { value: 'shift_schedules', label: 'shift_schedules.csv (shift_id, production_line, shift_time, workers_required, workers_available)' },
];

export default function DataIngestionModal({ isOpen, onClose, preprocessingReport, plantId, onUpload }) {
  const [datasetType, setDatasetType] = useState('machine_status');
  const [file, setFile] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!file) {
      setError('Please select a CSV file first.');
      return;
    }
    setUploading(true);
    setError('');
    setSuccessMsg('');
    try {
      const res = await onUpload(datasetType, file);
      setSuccessMsg(
        `Ingested ${res.rows_applied} rows into ${plantId} (${datasetType}) and regenerated ${res.pipeline_result.alerts_created} alerts.`
      );
      setFile(null);
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 bg-slate-900/45 backdrop-blur-sm flex items-center justify-center p-4">
      <div className="w-full max-w-2xl rounded-2xl border border-slate-200 bg-white p-6 space-y-5 shadow-2xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Database className="w-5 h-5 text-blue-600" />
            <h2 className="text-lg font-bold text-slate-900">
              7-Dataset Ingestion & Preprocessing ({plantId})
            </h2>
          </div>
          <button onClick={onClose} className="text-slate-400 hover:text-slate-700">
            <X className="w-5 h-5" />
          </button>
        </div>

        {preprocessingReport && (
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-4 space-y-3">
            <p className="text-xs font-bold uppercase tracking-wider text-blue-600">
              Latest Preprocessing Verification Report
            </p>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="text-slate-500">Rows Ingested</span>
                <p className="text-base font-bold text-slate-900 mt-0.5">{preprocessingReport.records_ingested}</p>
              </div>
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="text-slate-500">Duplicates Removed</span>
                <p className="text-base font-bold text-amber-600 mt-0.5">{preprocessingReport.duplicates_removed}</p>
              </div>
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="text-slate-500">Missing Imputed</span>
                <p className="text-base font-bold text-blue-600 mt-0.5">{preprocessingReport.missing_values_imputed}</p>
              </div>
              <div className="rounded-lg bg-white p-2.5 border border-slate-200">
                <span className="text-slate-500">Reasons Normalized</span>
                <p className="text-base font-bold text-emerald-600 mt-0.5">
                  {preprocessingReport.downtime_reasons_normalized}
                </p>
              </div>
            </div>
            <p className="text-[11px] text-slate-600">
              Missingness indicators preserved (never zero-filled):{' '}
              <span className="font-mono text-slate-800">
                {(preprocessingReport.missing_indicators_preserved || []).join(', ') || 'N/A'}
              </span>
            </p>
          </div>
        )}

        <form onSubmit={handleSubmit} className="space-y-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">Dataset Type (All 7 Supported)</label>
            <select
              value={datasetType}
              onChange={(e) => setDatasetType(e.target.value)}
              className="w-full rounded-lg bg-white border border-slate-300 px-3 py-2 text-xs text-slate-900"
            >
              {DATASETS.map((ds) => (
                <option key={ds.value} value={ds.value}>
                  {ds.label}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1.5">
              Upload CSV File (max 5 MB, validated with atomic rollback)
            </label>
            <input
              type="file"
              accept=".csv"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="w-full rounded-lg bg-slate-50 border border-slate-300 px-3 py-2 text-xs text-slate-700 file:mr-3 file:rounded file:border-0 file:bg-blue-600 file:px-3 file:py-1 file:text-xs file:font-semibold file:text-white"
            />
          </div>

          {error && <p className="text-xs text-rose-600 font-medium">{error}</p>}
          {successMsg && (
            <p className="text-xs text-emerald-600 flex items-center gap-1.5 font-medium">
              <CheckCircle2 className="w-4 h-4" /> {successMsg}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-lg bg-slate-100 text-xs font-semibold text-slate-700 hover:bg-slate-200"
            >
              Close
            </button>
            <button
              type="submit"
              disabled={uploading}
              className="px-4 py-2 rounded-lg bg-blue-600 hover:bg-blue-700 text-xs font-semibold text-white inline-flex items-center gap-1.5"
            >
              <Upload className="w-3.5 h-3.5" />
              {uploading ? 'Validating & Running ML...' : 'Ingest & Run AI Pipeline'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
