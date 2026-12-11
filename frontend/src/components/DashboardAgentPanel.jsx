import React, { useEffect, useRef, useState } from 'react';
import { Bot, Send } from 'lucide-react';
import { api } from '../api/client';

const PLANNING_PROMPT = "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC.";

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
        actionId: response.action_id,
        approval: response.status === 'approval_required' ? 'pending' : null,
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
    <aside className="surface dashboard-agent-panel" aria-label="AI Agent">
      <div className="dashboard-panel-heading">
        <h2>AI Agent</h2>
        <span className="agent-status-badge"><Bot size={13} aria-hidden="true" /> Agent mode · {model || 'checking model'}</span>
      </div>
      <div ref={scrollRef} className="agent-conversation" role="log" aria-label="Agent conversation" aria-live="polite">
        {!messages.length && (
          <div className="agent-message assistant">
            Ask the agent to plan tomorrow or compare the published controller evidence.{' '}
            <button type="button" className="agent-prompt" onClick={() => sendMessage(PLANNING_PROMPT)} disabled={!model || busy}>
              Plan tomorrow and compare controllers
            </button>
          </div>
        )}
        {messages.map(message => (
          <React.Fragment key={message.id}>
            <div className={`agent-message ${message.role}`}>{message.text}</div>
            {message.role === 'assistant' && message.toolCalls.map((call, index) => {
              const callStatus = call.result?.status;
              const waiting = call.name === 'run_simulation' && message.approval === 'pending';
              return (
                <section className={waiting ? 'agent-approval-card' : 'agent-tool-card'} key={`${message.id}-${index}`}>
                  <header>
                    <code>{call.name}</code>
                    <span className={waiting ? '' : 'tool-done'}>{waiting ? 'Approval needed' : callStatus || 'done'}</span>
                  </header>
                  <pre>{JSON.stringify(call.args || {}, null, 2)}</pre>
                  {waiting && message.actionId && (
                    <div className="agent-approval-actions">
                      <button type="button" className="agent-approve" onClick={() => decideAction(message.id, 'approve')} disabled={busy}>Approve</button>
                      <button type="button" className="agent-reject" onClick={() => decideAction(message.id, 'reject')} disabled={busy}>Reject</button>
                    </div>
                  )}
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
          <Send size={15} aria-hidden="true" />
          <span>Send</span>
        </button>
      </form>
    </aside>
  );
}
