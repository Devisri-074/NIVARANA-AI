import React from 'react';
import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import LoginScreen from '../components/LoginScreen';
import RiskRecommendationsScreen from '../components/RiskRecommendationsScreen';
import DataIngestionModal from '../components/DataIngestionModal';

describe('Nivarana AI Frontend Interactions & RBAC', () => {
  it('fills demo role credentials and submits login', () => {
    const onLogin = vi.fn().mockResolvedValue({});
    render(<LoginScreen onLogin={onLogin} />);

    fireEvent.click(screen.getByText('Maintenance Engineer'));
    const submitBtn = screen.getByRole('button', { name: /Sign In with JWT Security/i });
    fireEvent.click(submitBtn);

    expect(onLogin).toHaveBeenCalledWith('karthik.nair@nivarana.ai', 'Maint@123');
  });

  it('enforces RBAC on recommendation approvals in UI', () => {
    const alertsData = {
      alerts: [
        {
          alert_id: 'ALT-M-101',
          machine_id: 'M-101',
          production_line: 'Line A',
          category: 'Machine Downtime',
          title: 'M-101 Overheating',
          severity: 'Critical',
          risk_score: 88,
          root_cause: 'High temp',
          business_impact: 'Stoppage risk',
          ai_explanation: 'Temp exceeded 90C',
          status: 'Open',
          recommendations: [
            {
              recommendation_id: 'REC-1',
              action: 'Inspect cooling valve',
              owner_role: 'Maintenance Engineer',
              expected_outcome: 'Prevent stoppage',
              approval_status: 'Pending',
            },
          ],
        },
      ],
      audit_logs: [],
    };

    const { rerender } = render(
      <RiskRecommendationsScreen
        alertsData={alertsData}
        role="Plant Manager"
        onAlertAction={vi.fn()}
        onRecDecision={vi.fn()}
      />
    );
    expect(screen.getByRole('button', { name: /Approve/i })).toBeInTheDocument();

    rerender(
      <RiskRecommendationsScreen
        alertsData={alertsData}
        role="Production Supervisor"
        onAlertAction={vi.fn()}
        onRecDecision={vi.fn()}
      />
    );
    expect(screen.queryByRole('button', { name: /Approve/i })).not.toBeInTheDocument();
    expect(screen.getByText('Manager Approval Required')).toBeInTheDocument();
  });

  it('exposes all 7 CSV datasets in DataIngestionModal', () => {
    render(
      <DataIngestionModal
        isOpen={true}
        onClose={vi.fn()}
        preprocessingReport={null}
        plantId="PLANT-SOUTH"
        onUpload={vi.fn()}
      />
    );
    const select = screen.getByRole('combobox');
    expect(select.options).toHaveLength(7);
  });
});
