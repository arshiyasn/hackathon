import { useEffect, useRef, useState } from 'react';
import { Mic, MicOff } from 'lucide-react';
import { useLanguage } from '../../context/LanguageContext';

export function VoiceInputButton({ onTranscript, className = '' }) {
  const { lang, t } = useLanguage();
  const [listening, setListening] = useState(false);
  const [error, setError] = useState('');
  const recognitionRef = useRef(null);

  const SpeechRecognitionAPI =
    typeof window !== 'undefined'
      ? window.SpeechRecognition || window.webkitSpeechRecognition
      : null;

  useEffect(() => {
    return () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {
          // ignore
        }
      }
    };
  }, []);

  const toggle = () => {
    setError('');
    if (!SpeechRecognitionAPI) {
      setError('Voice input is not supported in this browser. Please type your complaint.');
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRecognitionAPI();
    recognition.lang = lang === 'te' ? 'te-IN' : 'en-IN';
    recognition.continuous = false;
    recognition.interimResults = false;

    recognition.onstart = () => setListening(true);
    recognition.onresult = (event) => {
      const spoken = Array.from(event.results || [])
        .map((r) => r[0]?.transcript || '')
        .join(' ')
        .trim();
      if (spoken) onTranscript?.(spoken);
    };
    recognition.onerror = (event) => {
      setListening(false);
      if (event.error === 'not-allowed') {
        setError('Microphone permission denied. Please allow access or type manually.');
      } else {
        setError('Could not capture voice input. Please try again or type manually.');
      }
    };
    recognition.onend = () => setListening(false);

    recognitionRef.current = recognition;
    try {
      recognition.start();
    } catch {
      setListening(false);
      setError('Unable to start microphone.');
    }
  };

  return (
    <div className={`inline-flex flex-col items-start gap-1 ${className}`}>
      <button
        type="button"
        onClick={toggle}
        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border transition-colors ${
          listening
            ? 'bg-red-50 text-red-700 border-red-300'
            : 'bg-teal-50 text-civic-teal border-teal-200 hover:bg-teal-100'
        }`}
      >
        {listening ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
        {listening ? t('voiceStop') : t('voiceStart')}
        <span className="text-[10px] opacity-75">({lang === 'te' ? 'తెలుగు' : 'EN'})</span>
      </button>
      {error && <span className="text-[11px] text-amber-700">{error}</span>}
    </div>
  );
}
