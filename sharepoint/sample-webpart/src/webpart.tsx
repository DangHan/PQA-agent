/**
 * PQA Agent Web Part – sample React/TSX for SPFx.
 * Trong SPFx project: import component này và render trong web part; cấu hình propertyPane cho apiBaseUrl.
 */
import * as React from 'react';

export interface IPQAReport {
  overall_status: string;
  DD?: string;
  Source?: string;
  'IT/ST'?: string;
  User_Guide?: string;
  Release_Note?: string;
  Overview?: string;
  violations?: Array<{ category?: string; code?: string; message?: string; file_paths?: string[] }>;
}

export interface IPQAWebPartProps {
  apiBaseUrl: string;
}

export const PQAWebPart: React.FunctionComponent<IPQAWebPartProps> = (props) => {
  const [inputText, setInputText] = React.useState('');
  const [report, setReport] = React.useState<IPQAReport | null>(null);
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);

  const runCheck = React.useCallback(() => {
    const base = (props.apiBaseUrl || '').trim().replace(/\/$/, '');
    const text = (inputText || '').trim();
    if (!base || !text) {
      setError('Nhập API Base URL và input chuẩn.');
      return;
    }
    setError(null);
    setReport(null);
    setLoading(true);
    fetch(`${base}/check-release`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ input_text: text }),
    })
      .then((r) => (r.ok ? r.json() : r.json().then((j) => Promise.reject(new Error(j.detail || r.statusText)))))
      .then((data) => {
        setReport(data);
      })
      .catch((e) => {
        setError(e.message || String(e));
      })
      .finally(() => {
        setLoading(false);
      });
  }, [props.apiBaseUrl, inputText]);

  return (
    <div style={{ padding: 16, fontFamily: 'Segoe UI' }}>
      <h2>PQA Agent – Kiểm tra Release</h2>
      <div>
        <label>Input chuẩn (mục 4)</label>
        <textarea
          value={inputText}
          onChange={(e) => setInputText(e.target.value)}
          rows={12}
          style={{ width: '100%', boxSizing: 'border-box' }}
          placeholder="Tên dự án: XXXXXXXX&#10;Ngày release: ...&#10;Sản phẩm bàn giao: ..."
        />
      </div>
      <button onClick={runCheck} disabled={loading} style={{ marginTop: 8 }}>
        {loading ? 'Đang kiểm tra...' : 'Run PQA Check'}
      </button>
      {error && <p style={{ color: '#d13438' }}>{error}</p>}
      {report && (
        <div style={{ marginTop: 16, border: '1px solid #ccc', padding: 12 }}>
          <p style={{ fontWeight: 700, color: report.overall_status === 'PASS' ? '#107c10' : '#d13438' }}>
            Overall: {report.overall_status}
          </p>
          <p>
            DD: {report.DD || 'N/A'} | Source: {report.Source || 'N/A'} | IT/ST: {report['IT/ST'] || 'N/A'} | User
            Guide: {report.User_Guide || 'N/A'} | Release Note: {report.Release_Note || 'N/A'} | Overview:{' '}
            {report.Overview || 'N/A'}
          </p>
          {report.violations && report.violations.length > 0 && (
            <ul>
              {report.violations.map((v, i) => (
                <li key={i}>
                  [{v.category}] {v.code}: {v.message}
                  {v.file_paths && v.file_paths.length ? ` — ${v.file_paths.join(', ')}` : ''}
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
};

export default PQAWebPart;
