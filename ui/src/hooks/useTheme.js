import { useState, useEffect } from 'react';

const defaultTheme = {
  colors: {
    primary: '#3B82F6',
    secondary: '#10B981',
    danger: '#EF4444',
    background: '#FFFFFF',
    text: '#1F2937',
  },
  typography: { fontFamily: 'Inter, sans-serif', fontSize: 16, lineHeight: 1.5 },
  spacing: { baseUnit: 8 },
  darkMode: false,
};

function applyThemeToDOM(theme) {
  const root = document.documentElement;
  root.style.setProperty('--color-primary', theme.colors.primary);
  root.style.setProperty('--color-secondary', theme.colors.secondary);
  root.style.setProperty('--spacing-base', `${theme.spacing.baseUnit}px`);
}

export function useTheme() {
  const [theme, setTheme] = useState(null);
  const apiUrl = process.env.REACT_APP_API_URL || 'http://localhost:8000';

  useEffect(() => {
    fetch(`${apiUrl}/api/v1/theme/current`)
      .then((res) => res.json())
      .then((data) => {
        setTheme(data);
        applyThemeToDOM(data);
      })
      .catch(() => {
        setTheme(defaultTheme);
        applyThemeToDOM(defaultTheme);
      });
  }, [apiUrl]);

  return theme || defaultTheme;
}
