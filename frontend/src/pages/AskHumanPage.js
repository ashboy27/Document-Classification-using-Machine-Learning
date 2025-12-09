import React, { useMemo, useState } from 'react';
import { useLocation, useNavigate } from 'react-router-dom';

export default function AskHumanPage() {
  const location = useLocation();
  const navigate = useNavigate();
  const askHuman = useMemo(() => {
    const raw = location.state?.askHuman;
    if (Array.isArray(raw)) return raw;
    if (raw && typeof raw === 'object') return Object.values(raw);
    return [];
  }, [location.state]);
  const uploadResults = useMemo(() => Array.isArray(location.state?.uploadResults) ? location.state.uploadResults : [], [location.state]);
  const filePaths = useMemo(() => Array.isArray(location.state?.file_paths) ? location.state.file_paths : [], [location.state]);
  const extractedFeilds = useMemo(() => Array.isArray(location.state?.extracted_feilds) ? location.state.extracted_feilds : [], [location.state]);
  const userId = location.state?.user_id || 1;
  const pathToDoc = useMemo(() => {
    const map = {};
    for (const u of uploadResults) {
      if (u?.file_path && u?.id != null) map[u.file_path] = { id: u.id, title: u.title };
    }
    return map;
  }, [uploadResults]);
  const [message, setMessage] = useState('');
  const [decisions, setDecisions] = useState({}); // path -> {id, label}
  const [suggestionsMap, setSuggestionsMap] = useState({}); // path -> suggestions array
  const [fieldErrors, setFieldErrors] = useState({}); // path -> error string

  const handleSuggest = async (path, val) => {
    if (!val) {
      setSuggestionsMap((prev) => ({ ...prev, [path]: [] }));
      return;
    }
    try {
      const res = await fetch(`http://127.0.0.1:8000/classification-suggestions/?q=${encodeURIComponent(val)}`);
      const data = await res.json();
      setSuggestionsMap((prev) => ({ ...prev, [path]: data.suggestions || [] }));
    } catch (err) {
      setMessage(`Suggestion lookup failed: ${err.message}`);
    }
  };

  const handleSubmit = async () => {
    const mapping = {};
    const newFieldErrors = {};
    for (const path of askHuman) {
      const choice = decisions[path];
      if (choice?.id) {
        mapping[path] = choice.id;
        continue;
      }
      if (choice?.label) {
        // Send label to backend which will create/get ClassificationOption
        mapping[path] = { label: choice.label };
        continue;
      }
      newFieldErrors[path] = 'Classification required';
    }
    setFieldErrors(newFieldErrors);
    if (Object.keys(mapping).length === 0) {
      setMessage('Please select at least one classification');
      return;
    }
    try {
      const res = await fetch('http://127.0.0.1:8000/save-cluster-decisions/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ decisions: mapping, file_paths: filePaths, extracted_feilds: extractedFeilds, user_id: userId }),
      });
      if (res.ok) {
        setMessage('Classifications sent');
        // After success, navigate back to upload and clear state
        navigate('/upload');
      } else {
        const txt = await res.text();
        setMessage(`Failed to send: ${txt}`);
      }
    } catch (err) {
      setMessage(`Error: ${err.message}`);
    }
  };

  if (!askHuman || askHuman.length === 0) {
    return (
      <div>
        <h1>Ask Human</h1>
        <p>No pending items. Upload new files to see items requiring confirmation.</p>
        <button type="button" onClick={() => navigate('/upload')}>Go to Upload</button>
      </div>
    );
  }

  return (
    <div>
      <h1>Ask Human</h1>
      {message && <p>{message}</p>}
      <ul>
        {askHuman.map((path) => {
          const doc = pathToDoc[path];
          const downloadUrl = doc?.id != null ? `http://127.0.0.1:8000/download/${doc.id}/` : null;
          return (
            <li key={path} style={{ marginBottom: 16 }}>
              <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
                <div style={{ width: 220, height: 160, border: '1px solid #ddd', display: 'flex', alignItems: 'center', justifyContent: 'center', background: '#fafafa' }}>
                  {downloadUrl ? (
                    <img src={downloadUrl} alt={doc?.title || 'document'} style={{ maxWidth: '100%', maxHeight: '100%', objectFit: 'contain' }} />
                  ) : (
                    <span style={{ fontSize: '0.8rem', color: '#777' }}>{path}</span>
                  )}
                </div>
                <div style={{ flex: 1 }}>
                  <input
                    type="text"
                    placeholder="Enter classification"
                    value={decisions[path]?.label || ''}
                    onChange={(e) => {
                      const val = e.target.value;
                      setDecisions((prev) => ({ ...prev, [path]: { id: null, label: val } }));
                      handleSuggest(path, val);
                      setFieldErrors((prev) => ({ ...prev, [path]: '' }));
                    }}
                    style={{ width: '100%', marginTop: 4 }}
                  />
                  {fieldErrors[path] && (
                    <div style={{ color: '#c00', fontSize: '0.85rem', marginTop: 4 }}>{fieldErrors[path]}</div>
                  )}
                  {Array.isArray(suggestionsMap[path]) && suggestionsMap[path].length > 0 && (
                    <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 6 }}>
                      {suggestionsMap[path].map((s) => (
                        <button
                          type="button"
                          key={`${path}-${s.id}`}
                          onClick={() => {
                            setDecisions((prev) => ({ ...prev, [path]: { id: s.id, label: s.name } }));
                            setFieldErrors((prev) => ({ ...prev, [path]: '' }));
                          }}
                        >
                          {s.name}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            </li>
          );
        })}
      </ul>
      <button type="button" onClick={handleSubmit} style={{ marginTop: 10 }}>
        Submit Classifications
      </button>
    </div>
  );
}
