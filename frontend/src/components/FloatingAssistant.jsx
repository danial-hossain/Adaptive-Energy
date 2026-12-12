import React, { createContext, useContext, useEffect, useRef, useState } from 'react';
import { Bot, X, Minus, Send, ChevronDown, MessageCircle, Loader2 } from 'lucide-react';
import { useDataSource } from '../context/DataSourceContext';
import { api } from '../api/client';

export const AssistantContext = createContext(() => {});
export const useAssistant = () => useContext(AssistantContext);

const getProviderModels = (status, provider) => {
  const providerStatus = status?.providers?.[provider];
  if (Array.isArray(providerStatus?.models)) return providerStatus.models;
  if (provider === 'ollama' && Array.isArray(status?.ollama_models)) return status.ollama_models;
  const geminiModel = status?.gemini_model;
  return provider === 'gemini' && geminiModel ? [geminiModel] : [];
};

export default function FloatingAssistant({
  open,
  setOpen,
  initialPrompt = '',
  setInitialPrompt = () => {},
  hidden = false,
}) {
  const { source, activeMeta } = useDataSource();
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState(null);
  const [provider, setProvider] = useState('');
  const [model, setModel] = useState('');
  const [research, setResearch] = useState(false);
  const [error, setError] = useState('');
  const inputRef = useRef(null);
  const streamRef = useRef(null);
  const triggerRef = useRef(null);
  const previousFocus = useRef(null);
  const close = () => { setOpen(false); (previousFocus.current?.isConnected ? previousFocus.current : triggerRef.current)?.focus(); };
  useEffect(() => {
    if (!open) return;
    previousFocus.current = document.activeElement;
    inputRef.current?.focus({ preventScroll: true });
    const escape = e => { if (e.key === 'Escape') { e.preventDefault(); close(); } };
    document.addEventListener('keydown', escape);
    return () => document.removeEventListener('keydown', escape);
  }, [open]);
  useEffect(() => {
    if (open && initialPrompt) {
      setInput(initialPrompt);
      setInitialPrompt('');
    }
  }, [open, initialPrompt, setInitialPrompt]);
  const refreshStatus = () => api.getAssistantStatus().then(result => {
    setStatus(result);
  }).catch(() => setStatus({ unavailable: true }));
  useEffect(() => { if (open && !status) refreshStatus(); }, [open, status]);
  useEffect(() => {
    if (status && !status.unavailable && !provider) setProvider(status.default_provider || 'ollama');
  }, [status, provider]);
  useEffect(() => {
    if (!status || !provider) return;
    const models = getProviderModels(status, provider);
    const configuredModel = status.providers?.[provider]?.model;
    setModel(current => models.includes(current) ? current : models.includes(configuredModel) ? configuredModel : models[0] || '');
  }, [status, provider]);

  useEffect(() => { if (open && streamRef.current) streamRef.current.scrollTop = streamRef.current.scrollHeight; }, [messages, busy, open]);
  const providerStatus = status?.providers?.[provider];
  const providerModels = getProviderModels(status, provider);
  const providerAvailable = providerStatus?.available ?? (provider === 'gemini' && status?.gemini_configured);
  const send = async (question = input) => {
    const text = question.trim();
    if (!text || busy) return;
    if (!provider || !model) {
      setError('Wait for an available provider and model, or refresh assistant status.');
      return;
    }
    setError(''); setBusy(true); setInput('');
    const history = messages.slice(-6).map(m => ({ role: m.role === 'user' ? 'user' : 'model', content: m.text }));
    setMessages(prev => [...prev, { role: 'user', text }]);
    try {
      const response = await api.sendAssistantMessage(text, history, { provider, model, dataset_id: source !== 'none' ? source : undefined, research });
      if (!response.answer) throw new Error('The assistant did not return an answer. Please try again.');
      setMessages(prev => [...prev, { role: 'assistant', text: response.answer, sources: response.sources || [], provider: response.provider, model: response.model }]);
    } catch (e) { setError(e.message || 'The assistant is unavailable. Please try again.'); }
    finally { setBusy(false); inputRef.current?.focus({ preventScroll: true }); }
  };
  if (hidden) return null;
  return <>
    <section id="energy-assistant-window" hidden={!open} className="floating-assistant" role="dialog" aria-modal="false" aria-labelledby="floating-assistant-title">
      <header className="assistant-titlebar"><div className="assistant-avatar"><Bot size={21} /></div><div><h2 id="floating-assistant-title">Energy assistant</h2><p>{!status ? 'Checking assistant providers...' : status.unavailable ? 'Service unavailable' : provider === 'ollama' ? (providerAvailable ? 'Local Ollama available' : 'Local Ollama unavailable') : (providerAvailable ? 'Gemini configured' : 'Gemini not configured')}</p></div><button aria-label="Minimize assistant" onClick={close}><Minus size={18} /></button><button aria-label="Close assistant" onClick={close}><X size={18} /></button></header>
      <div className="assistant-provider-controls">
        <label className="assistant-provider-select"><span>Answer provider</span><select aria-label="Answer provider" value={provider} disabled={!status || status.unavailable || busy} onChange={event => setProvider(event.target.value)}><option value="ollama">Local Ollama</option><option value="gemini">Gemini cloud</option></select></label>
        <label className="assistant-provider-select"><span>Model</span><select aria-label="Assistant model" value={model} disabled={!providerModels.length || busy} onChange={event => setModel(event.target.value)}>{providerModels.map(item => <option key={item} value={item}>{item}</option>)}</select></label>
        <button type="button" aria-label="Refresh assistant connection" onClick={refreshStatus} disabled={busy}>Refresh</button>
      </div>
      <div className="assistant-scope">{provider === 'gemini' ? 'Questions and selected dataset summaries are sent to Google.' : 'Questions are processed by the selected model on this computer.'} {activeMeta ? `Active data: ${activeMeta.name}` : 'No site data selected; general guidance only.'}</div>
      <label className="assistant-research-toggle"><input type="checkbox" checked={research} disabled={busy} onChange={e => setResearch(e.target.checked)} />Include published research references</label>
      {status && !providerAvailable && <div className="assistant-upload-notice">{provider === 'ollama' ? 'Ollama is unavailable or the selected model is not installed. Start Ollama and choose an installed model.' : 'Gemini API is not configured on the server. Add GEMINI_API_KEY in the server environment and refresh.'}</div>}
      <div ref={streamRef} className="assistant-stream" role="log" aria-label="Conversation" aria-live="polite" aria-relevant="additions text">
        {!messages.length && <div className="assistant-welcome"><MessageCircle size={28} /><h3>Make sense of your energy.</h3><p>Ask about energy flows, battery decisions, or the results behind this project.</p><div className="assistant-prompts">{['How does the energy system work?', 'Why does battery charge matter?', 'How can I reduce peak energy use?'].map(q => <button disabled={busy || !provider || !model} key={q} onClick={() => send(q)}>{q}</button>)}</div></div>}
        {messages.map((m, i) => <article className={`assistant-message ${m.role}`} key={i}><span className="sr-only">{m.role === 'user' ? 'You' : 'Energy assistant'}:</span><div className="whitespace-pre-wrap break-words">{m.text}</div>{m.provider && <small>{m.provider === 'gemini' ? 'Gemini API' : m.provider}{m.model ? ` / ${m.model}` : ''}</small>}{m.sources?.length > 0 && <details><summary>{m.sources.length} sources <ChevronDown size={12} /></summary><ul>{m.sources.map((s,j) => <li key={j}>{s.title || 'Project reference'}</li>)}</ul></details>}</article>)}
        {busy && <div className="assistant-thinking" role="status"><Loader2 size={15} className="animate-spin" />Finding relevant information...</div>}
      </div>
      {error && <div className="assistant-error" role="alert">{error}</div>}
      <form className="assistant-composer" onSubmit={e => { e.preventDefault(); send(); }}><label className="sr-only" htmlFor="floating-question">Your energy question</label><input ref={inputRef} id="floating-question" value={input} onChange={e => setInput(e.target.value)} disabled={busy} placeholder="Ask an energy question..." maxLength={4000} /><button aria-label="Send message" disabled={busy || !input.trim() || !provider || !model}><Send size={18} /></button></form>
    </section>
    <button ref={triggerRef} className="assistant-launcher" data-tour="floating-assistant" onClick={() => open ? close() : setOpen(true)} aria-label={open ? 'Minimize energy assistant' : 'Open energy assistant'} aria-expanded={open} aria-controls="energy-assistant-window"><Bot size={23} /><span>Ask energy assistant</span>{open && <ChevronDown size={15} />}</button>
  </>;
}
