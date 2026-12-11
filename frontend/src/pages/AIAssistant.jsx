import React, { useState, useEffect, useRef } from 'react';
import { useLocation } from 'react-router-dom';
import {
  Bot,
  Send,
  Sparkles,
  Database,
  Layers,
  ShieldCheck,
  AlertTriangle,
  RefreshCw,
  Trash2,
  ExternalLink,
  ChevronDown,
  ChevronRight,
  BookOpen,
  Cpu,
  User,
  Check,
  X,
} from 'lucide-react';
import SectionHeader from '../components/SectionHeader';
import { api } from '../api/client';

const SUGGESTED_PROMPTS = [
  { label: 'How it works', text: 'How do solar, wind, batteries, and the grid work together?' },
  { label: 'Compare Strategies', text: 'What are the differences between the energy strategies?' },
  { label: 'Battery health', text: 'Why does battery state of charge matter and how is degradation calculated?' },
  { label: 'Challenging conditions', text: 'What happened during the compound adverse stress scenario?' },
  { label: 'Smart control', text: 'How does the system choose an energy strategy?' },
  { label: 'Research Limits', text: 'What are the scientific limitations of these simulation results?' },
];

const providerModels = (status, provider) => {
  const models = status?.providers?.[provider]?.models;
  if (Array.isArray(models)) return models;
  if (provider === 'ollama' && Array.isArray(status?.ollama_models)) return status.ollama_models;
  return provider === 'gemini' && status?.gemini_model ? [status.gemini_model] : [];
};

export default function AIAssistant() {
  const location = useLocation();
  const initialPrompt = location.state?.initialPrompt || '';
  const [messages, setMessages] = useState([
    {
      id: 'msg-init',
      sender: 'assistant',
      text: "Welcome! Ask me about campus energy, battery storage, forecasts, or study results. I can help explain the numbers and compare energy strategies.",
      sources: [
        { title: "README.md (Architecture)", type: "rag_document", source_file: "README.md" },
        { title: "MCP Tool: get_system_overview", type: "mcp_tool", source_file: "src/assistant/mcp_server.py" },
      ],
      data_provenance: "Verified Research Artifacts & Simulation Benchmark v1",
      model: "system-grounded",
      status: "initialized",
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [inputValue, setInputValue] = useState(initialPrompt);
  const [isLoading, setIsLoading] = useState(false);
  const [status, setStatus] = useState(null);
  const [provider, setProvider] = useState('');
  const [model, setModel] = useState('');
  const [agentMode, setAgentMode] = useState(Boolean(initialPrompt));
  const [approvingMessage, setApprovingMessage] = useState('');
  const [expandedSources, setExpandedSources] = useState({});
  const messagesContainerRef = useRef(null);

  useEffect(() => {
    if (initialPrompt) {
      setInputValue(initialPrompt);
      setAgentMode(true);
    }
  }, [initialPrompt]);

  useEffect(() => {
    async function loadStatus() {
      try {
        const res = await api.getAssistantStatus();
        setStatus(res);
      } catch (err) {
        console.warn('Could not load assistant status', err);
      }
    }
    loadStatus();
  }, []);

  useEffect(() => {
    if (status && !provider) setProvider(status.default_provider || 'ollama');
  }, [status, provider]);

  useEffect(() => {
    if (!status || !provider) return;
    const models = providerModels(status, provider);
    const configuredModel = status.providers?.[provider]?.model;
    setModel((current) => models.includes(current) ? current : models.includes(configuredModel) ? configuredModel : models[0] || '');
  }, [status, provider]);

  useEffect(() => {
    const container = messagesContainerRef.current;
    container?.scrollTo({ top: container.scrollHeight, behavior: 'smooth' });
  }, [messages, isLoading]);

  const toggleSource = (msgId) => {
    setExpandedSources((prev) => ({ ...prev, [msgId]: !prev[msgId] }));
  };
  const availableModels = providerModels(status, provider);
  const providerAvailable = status?.providers?.[provider]?.available
    ?? (provider === 'gemini' && status?.gemini_configured);

  const handleSend = async (textToSend) => {
    const text = (textToSend || inputValue).trim();
    if (!text || isLoading) return;
    if (!provider || !model) return;

    const userMessage = {
      id: `usr-${Date.now()}`,
      sender: 'user',
      text: text,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMessage]);
    setInputValue('');
    setIsLoading(true);

    try {
      const history = messages.slice(-4).map((m) => ({
        role: m.sender === 'user' ? 'user' : 'model',
        content: m.text,
      }));

      const res = agentMode
        ? await api.sendAgentMessage(text, { provider, model })
        : await api.sendAssistantMessage(text, history, { provider, model });

      const botMessage = {
        id: `bot-${Date.now()}`,
        sender: 'assistant',
        text: res.answer || 'No response received from the assistant.',
        sources: res.sources || [],
        data_provenance: res.data_provenance || 'Verified Research Artifacts & Simulation Benchmark v1',
        provider: res.provider,
        model: res.model || model,
        status: res.status || 'success',
        tool_calls: res.tool_calls || [],
        action_id: res.action_id,
        approval: res.status === 'approval_required' ? 'pending' : null,
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };

      setMessages((prev) => [...prev, botMessage]);
    } catch (err) {
      const errorMessage = {
        id: `err-${Date.now()}`,
        sender: 'assistant',
        text: 'The assistant is unavailable right now. Please try again shortly.',
        sources: [],
        data_provenance: 'Error',
        model: 'error',
        status: 'error',
        timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
      };
      setMessages((prev) => [...prev, errorMessage]);
    } finally {
      setIsLoading(false);
    }
  };

  const handleApproval = async (messageId, actionId, decision) => {
    if (approvingMessage) return;
    setApprovingMessage(messageId);
    try {
      const result = await api.approveAgentAction(actionId, decision);
      setMessages((previous) => previous.map((item) => item.id === messageId ? {
        ...item,
        text: result.answer || item.text,
        approval: result.status,
        action_id: null,
        tool_calls: item.tool_calls.map((call) => call.name === 'run_simulation'
          ? { ...call, result: result.result || { status: result.status, error: result.error } }
          : call),
      } : item));
    } catch (error) {
      setMessages((previous) => previous.map((item) => item.id === messageId ? {
        ...item,
        approval: 'error',
        approvalError: error.message,
      } : item));
    } finally {
      setApprovingMessage('');
    }
  };

  const clearChat = () => {
    setMessages([messages[0]]);
  };

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-8">
      {/* 1. Header & Live Grounding Indicators */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-extrabold text-slate-900 dark:text-slate-100 tracking-tight">
            Ask Your Energy AI
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1 max-w-2xl">
            Clear answers to your questions about energy use, storage, and study results.
          </p>
        </div>

        {/* Live Grounding Badges */}
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-blue-500/20 bg-blue-500/10 text-xs font-semibold text-blue-700 dark:text-blue-300">
            <Sparkles className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
            <span>{provider === 'ollama' ? (providerAvailable ? 'Local Ollama available' : 'Local Ollama unavailable') : (providerAvailable ? 'Gemini configured' : 'Gemini not configured')}</span>
            <span className={`w-2 h-2 rounded-full ${providerAvailable ? 'bg-blue-500 animate-pulse' : 'bg-amber-400'}`} />
          </div>

          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-medium text-slate-600 dark:text-slate-300">
            <Database className="w-3.5 h-3.5 text-cyan-500" />
            <span>Project knowledge</span>
          </div>

          <div className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-full border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-medium text-slate-600 dark:text-slate-300">
            <Cpu className="w-3.5 h-3.5 text-violet-500" />
            <span>Energy insights</span>
          </div>
        </div>
      </div>

      <div className="flex flex-wrap items-end gap-3">
      <button
        type="button"
        aria-pressed={agentMode}
        onClick={() => setAgentMode((active) => !active)}
        disabled={isLoading}
        className={`px-3 py-2 rounded-xl border text-xs font-semibold transition-colors ${agentMode ? 'bg-cyan-500/15 border-cyan-400 text-cyan-800 dark:text-cyan-200' : 'bg-white dark:bg-slate-900 border-slate-200 dark:border-slate-700 text-slate-600 dark:text-slate-300'}`}
      >
        Agent mode {agentMode ? 'on' : 'off'}
      </button>
        <label className="grid gap-1 text-xs font-semibold text-slate-600 dark:text-slate-300">
          Answer provider
          <select aria-label="Answer provider" value={provider} disabled={!status || isLoading} onChange={(event) => setProvider(event.target.value)} className="field min-w-44">
            <option value="ollama">Local Qwen2.5 via Ollama</option>
            <option value="gemini">Gemini cloud</option>
          </select>
        </label>
        <label className="grid gap-1 text-xs font-semibold text-slate-600 dark:text-slate-300">
          Model
          <select aria-label="Assistant model" value={model} disabled={!availableModels.length || isLoading} onChange={(event) => setModel(event.target.value)} className="field min-w-44">
            {availableModels.map((item) => <option key={item} value={item}>{item}</option>)}
          </select>
        </label>
        {status && !providerAvailable && <span className="text-xs text-amber-600 dark:text-amber-300">{provider === 'ollama' ? 'Ollama is offline or the selected model is not installed.' : 'Gemini needs a backend API key.'}</span>}
      </div>

      {/* 2. Suggested Quick Prompts Grid */}
      <div className="bg-white/90 dark:bg-slate-900/90 backdrop-blur-md rounded-3xl border border-slate-200/80 dark:border-slate-800/80 p-5 shadow-sm space-y-3">
        <div className="flex items-center justify-between">
          <span className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5">
            <BookOpen className="w-3.5 h-3.5 text-blue-500" />
            Recommended Questions
          </span>
          <button
            onClick={clearChat}
            className="text-xs text-slate-400 hover:text-slate-600 dark:hover:text-slate-200 flex items-center gap-1 transition-colors"
            title="Reset conversation"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Clear Chat
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
          {SUGGESTED_PROMPTS.map((prompt, idx) => (
            <button
              key={idx}
              onClick={() => handleSend(prompt.text)}
              disabled={isLoading || !provider || !model}
              className="text-left px-3.5 py-2.5 rounded-2xl bg-slate-50 dark:bg-slate-800/60 hover:bg-blue-50/60 dark:hover:bg-blue-950/30 border border-slate-200/60 dark:border-slate-700/60 hover:border-blue-500/40 text-xs text-slate-700 dark:text-slate-300 hover:text-blue-700 dark:hover:text-blue-300 transition-all flex items-center justify-between group"
            >
              <div className="truncate pr-2">
                <span className="font-bold block truncate">{prompt.label}</span>
                <span className="text-[11px] text-slate-400 truncate block">{prompt.text}</span>
              </div>
              <Sparkles className="w-3.5 h-3.5 text-slate-400 group-hover:text-blue-500 shrink-0 transition-colors" />
            </button>
          ))}
        </div>
      </div>

      {/* 3. Main Conversation Stream */}
      <div className="bg-white/90 dark:bg-slate-900/90 backdrop-blur-md rounded-3xl border border-slate-200/80 dark:border-slate-800/80 shadow-md overflow-hidden flex flex-col h-[600px]">
        {/* Messages Scroll Area */}
        <div ref={messagesContainerRef} className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex gap-3 ${msg.sender === 'user' ? 'justify-end' : 'justify-start'}`}
            >
              {msg.sender === 'assistant' && (
                <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-blue-600 to-sky-400 flex items-center justify-center flex-shrink-0 mt-0.5 shadow-md shadow-blue-500/20 text-white">
                  <Bot className="w-4 h-4" />
                </div>
              )}

              <div className={`max-w-[88%] sm:max-w-[78%] space-y-2`}>
                {/* Bubble Content */}
                <div
                  className={`p-4 rounded-2xl text-xs sm:text-sm leading-relaxed ${
                    msg.sender === 'user'
                      ? 'bg-blue-600 text-white rounded-br-none shadow-md'
                      : 'bg-slate-50 dark:bg-slate-800/90 text-slate-800 dark:text-slate-200 border border-slate-200/80 dark:border-slate-700/80 rounded-bl-none shadow-xs'
                  }`}
                >
                  <div className="whitespace-pre-wrap">{msg.text}</div>
                  {msg.provider && <div className="mt-2 text-[10px] font-semibold opacity-80">{msg.provider === 'ollama' ? 'Local Ollama' : 'Gemini'} · {msg.model}</div>}
                </div>

                {msg.sender === 'assistant' && msg.tool_calls?.length > 0 && (
                  <div className="space-y-2" aria-label="Agent tool calls">
                    {msg.tool_calls.map((call, index) => {
                      const result = call.result || {};
                      const waiting = call.name === 'run_simulation' && msg.approval === 'pending';
                      return (
                        <section key={`${msg.id}-tool-${index}`} className="rounded-xl border border-slate-200 dark:border-slate-700 bg-white/80 dark:bg-slate-950/70 p-3 text-xs">
                          <div className="flex items-center justify-between gap-2">
                            <strong className="text-slate-800 dark:text-slate-100">{call.name}</strong>
                            <span className={`rounded-full px-2 py-0.5 font-semibold ${waiting ? 'bg-amber-100 text-amber-800 dark:bg-amber-900/50 dark:text-amber-200' : 'bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300'}`}>
                              {waiting ? 'Approval needed' : result.status || 'completed'}
                            </span>
                          </div>
                          <pre className="mt-2 overflow-x-auto whitespace-pre-wrap break-words text-[11px] text-slate-600 dark:text-slate-300">{JSON.stringify(call.args || {}, null, 2)}</pre>
                          {waiting && msg.action_id && (
                            <div className="mt-3 flex flex-wrap gap-2">
                              <button type="button" onClick={() => handleApproval(msg.id, msg.action_id, 'approve')} disabled={approvingMessage === msg.id} className="inline-flex items-center gap-1 rounded-lg bg-cyan-500 px-3 py-2 font-semibold text-slate-950 disabled:opacity-50">
                                <Check className="h-3.5 w-3.5" /> Approve
                              </button>
                              <button type="button" onClick={() => handleApproval(msg.id, msg.action_id, 'reject')} disabled={approvingMessage === msg.id} className="inline-flex items-center gap-1 rounded-lg border border-slate-400 px-3 py-2 font-semibold text-slate-700 dark:text-slate-200 disabled:opacity-50">
                                <X className="h-3.5 w-3.5" /> Reject
                              </button>
                            </div>
                          )}
                          {msg.approvalError && <p role="alert" className="mt-2 text-rose-600">{msg.approvalError}</p>}
                        </section>
                      );
                    })}
                  </div>
                )}

                {/* Sources & Grounding Metadata (Assistant Only) */}
                {msg.sender === 'assistant' && msg.sources && msg.sources.length > 0 && (
                  <div className="space-y-1.5 pl-1">
                    <button
                      onClick={() => toggleSource(msg.id)}
                      className="text-xs font-semibold text-slate-400 hover:text-blue-600 dark:hover:text-blue-400 flex items-center gap-1 transition-colors"
                    >
                      {expandedSources[msg.id] ? (
                        <ChevronDown className="w-3.5 h-3.5" />
                      ) : (
                        <ChevronRight className="w-3.5 h-3.5" />
                      )}
                      <span>View {msg.sources.length} sources</span>
                    </button>

                    {expandedSources[msg.id] && (
                      <div className="bg-slate-100 dark:bg-slate-950/80 rounded-xl p-3 border border-slate-200 dark:border-slate-800 space-y-1.5 text-xs text-slate-600 dark:text-slate-300">
                        {msg.sources.map((src, sIdx) => (
                          <div
                            key={sIdx}
                            className="flex items-center justify-between gap-2 py-1 border-b border-slate-200/60 dark:border-slate-800 last:border-none"
                          >
                            <div className="flex items-center gap-1.5 truncate">
                              <span
                                className={`px-1.5 py-0.5 rounded text-[10px] font-semibold ${
                                  src.type === 'mcp_tool'
                                    ? 'bg-blue-500/10 text-blue-600 dark:text-blue-400 border border-blue-500/20'
                                    : 'bg-cyan-500/10 text-cyan-600 dark:text-cyan-400 border border-cyan-500/20'
                                }`}
                              >
                                {src.type === 'mcp_tool' ? 'Energy data' : 'Project guide'}
                              </span>
                              <span className="truncate">{src.title}</span>
                            </div>
                            {src.relevance_score && (
                              <span className="text-[10px] text-slate-400 whitespace-nowrap">
                                Score: {(src.relevance_score * 100).toFixed(0)}%
                              </span>
                            )}
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Timestamp & Status */}
                <div
                  className={`text-[10px] text-slate-400 px-1 ${
                    msg.sender === 'user' ? 'text-right' : 'text-left'
                  }`}
                >
                  {msg.timestamp}
                </div>
              </div>

              {msg.sender === 'user' && (
                <div className="w-8 h-8 rounded-xl bg-slate-200 dark:bg-slate-700 flex items-center justify-center flex-shrink-0 mt-0.5 text-slate-700 dark:text-slate-200">
                  <User className="w-4 h-4" />
                </div>
              )}
            </div>
          ))}

          {/* Loading Indicator */}
          {isLoading && (
            <div className="flex gap-3 justify-start items-center">
              <div className="w-8 h-8 rounded-xl bg-gradient-to-tr from-blue-600 to-sky-400 flex items-center justify-center flex-shrink-0 animate-pulse text-white">
                <Bot className="w-4 h-4" />
              </div>
              <div className="p-3.5 rounded-2xl bg-slate-50 dark:bg-slate-800/80 border border-slate-200/80 dark:border-slate-700/60 rounded-bl-none text-xs text-slate-500 dark:text-slate-400 flex items-center gap-2">
                <RefreshCw className="w-3.5 h-3.5 animate-spin text-blue-500" />
                <span>Finding relevant energy insights...</span>
              </div>
            </div>
          )}

        </div>

        {/* Input Bar */}
        <div className="p-4 bg-slate-50/80 dark:bg-slate-950/70 border-t border-slate-200/80 dark:border-slate-800/80">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="flex items-center gap-2"
          >
            <input
              type="text"
              value={inputValue}
              onChange={(e) => setInputValue(e.target.value)}
              aria-label="Your energy question"
              placeholder="Ask about energy use, batteries, forecasts, or savings..."
              disabled={isLoading || !provider || !model}
              className="flex-1 bg-white dark:bg-slate-900 text-xs sm:text-sm text-slate-900 dark:text-slate-100 placeholder-slate-400 px-4 py-3 rounded-2xl border border-slate-200 dark:border-slate-700 focus:outline-hidden focus:ring-2 focus:ring-blue-500 transition-colors"
            />
            <button
              aria-label="Send message"
              type="submit"
              disabled={isLoading || !inputValue.trim() || !provider || !model}
              className="bg-blue-500 hover:bg-blue-400 disabled:bg-slate-200 dark:disabled:bg-slate-800 disabled:text-slate-400 text-slate-950 px-5 py-3 rounded-2xl font-bold text-xs sm:text-sm flex items-center gap-2 transition-all shadow-md shadow-blue-500/20"
            >
              <Send className="w-4 h-4" />
              <span className="hidden sm:inline">Send</span>
            </button>
          </form>
        </div>
      </div>

      {/* 4. Scientific Grounding Disclaimer */}
      <div className="p-4 rounded-2xl border border-slate-200 dark:border-slate-800 bg-white/60 dark:bg-slate-900/60 flex items-start gap-3 text-xs text-slate-500 dark:text-slate-400">
        <ShieldCheck className="w-5 h-5 text-blue-500 flex-shrink-0 mt-0.5" />
        <div className="space-y-0.5">
          <p className="font-bold text-slate-800 dark:text-slate-200">About these answers</p>
          <p className="leading-relaxed">
            Answers draw on project documents and simulation results. These describe a hypothetical campus and do not control real equipment.
          </p>
        </div>
      </div>
    </div>
  );
}
