import React, { useEffect, useRef, useState } from 'react';
import { Settings2 } from 'lucide-react';
import { api } from '../api/client';
import { GlassCard } from './DesignSystem';

const SUGGESTED_QUESTIONS = [
  "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC",
  'Explain the CVaR result',
  'What does the adaptive selector do?',
];

function formatToolCall(call) {
  const args = call.args && typeof call.args === 'object' && !Array.isArray(call.args)
    ? Object.entries(call.args).map(([key, value]) => `${key}=${JSON.stringify(value)}`).join(', ')
    : '';
  return `${call.name}(${args})`;
}

export default function DashboardAgentPanel({ status }) {
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [provider, setProvider] = useState(status?.default_provider || 'ollama');
  const scrollRef = useRef(null);

  useEffect(() => {
    if (status?.default_provider) setProvider(status.default_provider);
  }, [status?.default_provider]);

  useEffect(() => {
    if (scrollRef.current) scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
  }, [messages, busy]);

  const providerInfo = status?.providers?.[provider];
  const model = providerInfo?.model;

  async function sendMessage(message = input) {
    const text = message.trim();
    if (!text || busy) return;
    setError('');
    setBusy(true);
    setInput('');
    setMessages(previous => [...previous, { id: crypto.randomUUID(), role: 'user', text }]);
    try {
      const response = await api.sendAgentMessage(text, { provider, model });
      setMessages(previous => [...previous, {
        id: crypto.randomUUID(),
        role: 'assistant',
        text: response.answer || 'The agent returned no answer.',
        toolCalls: response.tool_calls || [],
        status: response.status,
        actionId: response.action_id,
        approval: response.action_id ? 'pending' : null,
        provider: response.provider || provider,
        model: response.model || model,
      }]);
    } catch (requestError) {
      setError(requestError.message || 'The agent could not answer.');
    } finally {
      setBusy(false);
    }
  }

  async function decideAction(messageId, decision) {
    const message = messages.find(item => item.id === messageId);
    if (!message?.actionId || busy) return;
    setBusy(true);
    setError('');
    try {
      const result = await api.approveAgentAction(message.actionId, decision);
      setMessages(previous => previous.map(item => item.id !== messageId ? item : {
        ...item,
        text: result.answer || item.text,
        actionId: null,
        approval: result.status,
        toolCalls: item.toolCalls.map(call => call.name === 'run_simulation'
          ? { ...call, result: result.result || { status: result.status, error: result.error } }
          : call),
      }));
    } catch (requestError) {
      setError(requestError.message || 'The approval decision could not be completed.');
    } finally {
      setBusy(false);
    }
  }

  return (
    <GlassCard as="aside" className="dashboard-agent-panel" aria-label="AI Agent" data-tour="dashboard-agent-panel">
      <div className="dashboard-panel-heading">
        <h2>AI Agent</h2>
        <span className="agent-status-badge">Agent mode · {model || 'checking model'}</span>
      </div>
      <div ref={scrollRef} className="agent-conversation" role="log" aria-label="Agent conversation" aria-live="polite">
        {!messages.length && (
          <div className="agent-empty-state">
            <p>Ask the agent to explain or plan the next 24 hours.</p>
            <div className="agent-suggestions" aria-label="Suggested questions">
              {SUGGESTED_QUESTIONS.map(question => (
                <button type="button" key={question} onClick={() => sendMessage(question)} disabled={!model || busy}>
                  {question}
                </button>
              ))}
            </div>
          </div>
        )}
        {messages.map(message => (
          <React.Fragment key={message.id}>
            <div className={`agent-message ${message.role}${message.status === 'error' ? ' is-error' : ''}`}>
              {message.text}
              {message.status === 'error' && <small>Agent unavailable · plain assistant fallback</small>}
            </div>
            {message.role === 'assistant' && message.toolCalls.map((call, index) => {
              const callStatus = call.result?.status;
              const waiting = call.name === 'run_simulation' && message.approval === 'pending';
              if (waiting) {
                return (
                  <section className="agent-approval-card" key={`${message.id}-${index}`}>
                    <strong>Approval needed</strong>
                    <code>{formatToolCall(call)}</code>
                    <div className="agent-approval-actions">
                      <button type="button" className="agent-approve" onClick={() => decideAction(message.id, 'approve')} disabled={busy}>Approve</button>
                      <button type="button" className="agent-reject" onClick={() => decideAction(message.id, 'reject')} disabled={busy}>Reject</button>
                    </div>
                  </section>
                );
              }
              return (
                <section className="agent-tool-card" key={`${message.id}-${index}`}>
                  <header>
                    <span className="agent-tool-name"><Settings2 size={13} aria-hidden="true" /><code>{formatToolCall(call)}</code></span>
                    <span className="tool-done">{callStatus || 'done'}</span>
                  </header>
                </section>
              );
            })}
          </React.Fragment>
        ))}
        {busy && <div className="agent-message assistant" role="status">Thinking…</div>}
      </div>
      {error && <p className="agent-error" role="alert">{error}</p>}
      <form className="dashboard-agent-form" onSubmit={event => { event.preventDefault(); sendMessage(); }}>
        <label className="sr-only" htmlFor="dashboard-agent-input">Ask the AI Agent</label>
        <input
          id="dashboard-agent-input"
          value={input}
          onChange={event => setInput(event.target.value)}
          placeholder="Ask about forecasts, battery or risk..."
          maxLength={4000}
          disabled={busy || !model}
        />
        <button type="submit" className="agent-send" aria-label="Send message" disabled={busy || !input.trim() || !model}>
          <span>Send</span>
        </button>
      </form>
    </GlassCard>
  );
}
