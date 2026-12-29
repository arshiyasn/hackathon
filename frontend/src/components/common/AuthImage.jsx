import { useEffect, useState } from 'react';
import { ImageOff } from 'lucide-react';
import api from '../../services/api';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').trim();

function resolveUploadOrigin() {
  if (/^https?:\/\//i.test(API_BASE_URL)) {
    try {
      return new URL(API_BASE_URL).origin;
    } catch {
      return '';
    }
  }
  return '';
}

/**
 * Loads protected complaint images using JWT Authorization headers via Axios blob
 * instead of exposing tokens in URL query strings.
 */
export function AuthImage({ src, alt = 'Complaint photograph', className = '' }) {
  const [blobUrl, setBlobUrl] = useState('');
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!src) {
      setBlobUrl('');
      setFailed(false);
      return undefined;
    }

    // Public static assets (/images/*) or already-created blob/data URLs render directly
    if (
      src.startsWith('blob:') ||
      src.startsWith('data:') ||
      src.startsWith('/images/') ||
      src.startsWith('http://') ||
      src.startsWith('https://')
    ) {
      setBlobUrl(src);
      setFailed(false);
      return undefined;
    }

    let cancelled = false;
    let localUrl = '';

    // Route /uploads/* to the backend API origin (cross-origin in production, Vite proxy in dev)
    const uploadOrigin = resolveUploadOrigin();
    api
      .get(src, { baseURL: uploadOrigin, responseType: 'blob' })
      .then((res) => {
        if (cancelled) return;
        localUrl = URL.createObjectURL(res.data);
        setBlobUrl(localUrl);
        setFailed(false);
      })
      .catch(() => {
        if (!cancelled) {
          setBlobUrl('');
          setFailed(true);
        }
      });

    return () => {
      cancelled = true;
      if (localUrl) URL.revokeObjectURL(localUrl);
    };
  }, [src]);

  if (!src) return null;

  if (failed) {
    return (
      <div
        className={`flex flex-col items-center justify-center bg-slate-100 text-slate-400 text-xs p-4 rounded-xl border border-slate-200 ${className}`}
      >
        <ImageOff className="w-5 h-5 mb-1" />
        <span>Image unavailable</span>
      </div>
    );
  }

  if (!blobUrl) {
    return <div className={`animate-pulse bg-slate-200 rounded-xl ${className}`} />;
  }

  return <img src={blobUrl} alt={alt} className={className} loading="lazy" />;
}
