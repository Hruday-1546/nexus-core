import React, { useState, useEffect } from 'react';
import { useTheme } from './hooks/useTheme';

function App() {
  const theme = useTheme();
  const [apiStatus, setApiStatus] = useState('checking...');
  const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

  useEffect(() => {
    fetch(`${apiUrl}/health`)
      .then((res) => res.json())
      .then((data) => setApiStatus(data.status))
      .catch(() => setApiStatus('unreachable'));
  }, [apiUrl]);

  return (
    <div style={{ fontFamily: theme.typography.fontFamily, padding: theme.spacing.baseUnit * 4 }}>
      <h1 style={{ color: theme.colors.primary }}>Nexus One</h1>
      <p>Foundation Core API status: <strong>{apiStatus}</strong></p>
    </div>
  );
}

export default App;
