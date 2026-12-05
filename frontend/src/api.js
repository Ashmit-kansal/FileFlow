export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

export async function api(path, options = {}) {
  const response = await fetch('/api' + path, {
    credentials: 'same-origin',
    headers: { 'Content-Type': 'application/json' },
    ...options,
    body: options.body ? JSON.stringify(options.body) : undefined,
  });
  if (!response.ok) {
    if (response.status === 401 && path !== '/auth/login' && path !== '/auth/me') {
      window.dispatchEvent(new CustomEvent('fileflow:unauthorized'));
    }
    const data = await response.json().catch(() => ({}));
    const msg = Array.isArray(data.detail)
      ? data.detail.map(x => `${x.loc.at(-1)}: ${x.msg}`).join('; ')
      : data.detail || 'Unable to connect to the server';
    throw new ApiError(msg, response.status);
  }
  return response.json();
}

export function fileToUploadPayload(file, isPublic = true) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || '');
      const base64 = result.includes(',') ? result.split(',', 2)[1] : result;
      resolve({
        filename: file.name,
        content_type: file.type || 'application/octet-stream',
        content_base64: base64,
        is_public: isPublic,
      });
    };
    reader.onerror = () => reject(new Error(`Unable to read ${file.name}`));
    reader.readAsDataURL(file);
  });
}

export const labels = {
  citizen: 'Citizen',
  officer: 'Section Officer',
  clerk: 'Clerk / Staff',
  monitor: 'Monitoring Authority',
  admin: 'Administrator',
};

export const reason = value => (value || 'unclassified').replaceAll('_', ' ');
