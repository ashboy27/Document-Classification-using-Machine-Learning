import React, { useEffect, useState } from 'react';

export default function RequiredFieldsPage() {
  const [fields, setFields] = useState(['']); // dynamic list of field inputs
  const [classification, setClassification] = useState('');
  const [message, setMessage] = useState('');
  const [items, setItems] = useState([]);

  const fetchItems = () => {
    fetch('http://127.0.0.1:8000/required-fields/')
      .then(res => res.json())
      .then(data => setItems(data.items || []))
      .catch(() => {});
  };

  useEffect(() => { fetchItems(); }, []);

  const addField = () => {
    setFields(prev => [...prev, '']);
  };

  const removeField = (index) => {
    setFields(prev => prev.filter((_, i) => i !== index));
  };

  const updateField = (index, value) => {
    setFields(prev => prev.map((v, i) => (i === index ? value : v)));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    const fieldsArray = fields.map(s => s.trim()).filter(Boolean);
    if (fieldsArray.length === 0 || !classification.trim()) {
      setMessage('Please enter one or more fields and a classification');
      return;
    }
    try {
      const res = await fetch('http://127.0.0.1:8000/required-fields/', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ required_fields: fieldsArray, classification: classification.trim() }),
      });
      if (res.ok) {
        setMessage('Entry saved');
        setRequiredFields('');
        setClassification('');
        fetchItems();
      } else {
        const txt = await res.text();
        setMessage(`Failed: ${txt}`);
      }
    } catch (err) {
      setMessage(`Error: ${err.message}`);
    }
  };

  return (
    <div>
      <h1>Required Fields Config</h1>
      <form onSubmit={handleSubmit}>
        <div>
          <label>Required Fields</label>
          <div>
            {fields.map((val, idx) => (
              <div key={idx} style={{display:'flex', gap:8, alignItems:'center', marginBottom:8}}>
                <input
                  type="text"
                  value={val}
                  onChange={e => updateField(idx, e.target.value)}
                  style={{flex:1}}
                  placeholder={`Field ${idx+1}`}
                />
                {fields.length > 1 && (
                  <button type="button" onClick={() => removeField(idx)}>-</button>
                )}
              </div>
            ))}
            <div>
              <button type="button" onClick={addField}>+ Add Field</button>
            </div>
          </div>
        </div>
        <div style={{marginTop:10}}>
          <label>Classification</label>
          <input type="text" value={classification} onChange={e => setClassification(e.target.value)} style={{width:'100%'}} />
        </div>
        <button type="submit" style={{marginTop:10}}>Save</button>
      </form>
      {message && <p>{message}</p>}
      <div style={{marginTop:20}}>
        <h2>Existing Entries</h2>
        <table>
          <thead>
            <tr>
              <th>ID</th>
              <th>Required Fields</th>
              <th>Classification</th>
            </tr>
          </thead>
          <tbody>
            {items.map(it => (
              <tr key={it.id}>
                <td>{it.id}</td>
                <td>{Array.isArray(it.required_fields) ? it.required_fields.join(', ') : ''}</td>
                <td>{it.classification}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
