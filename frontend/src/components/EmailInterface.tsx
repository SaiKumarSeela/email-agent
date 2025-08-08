import { useState, useEffect, useRef } from 'react';
import { Send, Edit3, Copy, RefreshCw, Play, Pause, Trash2, AlertTriangle, Mail, X, Check, X as XIcon } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Textarea } from '@/components/ui/textarea';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { toast } from 'sonner';
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog";

interface Model {
  id: string;
  name: string;
  description: string;
  parameters: string;
  tensorType: string;
  size: string;
  performance: string;
}

interface CustomerEmail {
  id: string;
  subject: string;
  email_body: string;
  created_at: string;
}

interface EmailResponse {
  email_id: string;
  subject: string;
  email_body: string;
  ai_response: string;
  response_time: number;
  accuracy: number;
  model_used: string;
  processed_at: string;
}

interface ChatMessage {
  id: string;
  type: 'customer' | 'ai';
  content: string;
  subject?: string;
  timestamp: string;
  emailId?: string;
  isEditing?: boolean;
  editedContent?: string;
  isCompleted?: boolean; // Track if this email conversation is completed
}

interface SentEmail {
  id: string;
  subject: string;
  customer_email: string;
  ai_response: string;
  response_time: number;
  accuracy: number;
  model_used: string;
  created_at: string;
  sent_at: string;
  status: string;
}

interface EmailInterfaceProps {
  connectedCampaigns: { campaignId: string; model: Model }[];
  activeCampaignId: string | null;
  setActiveCampaignId: (id: string | null) => void;
  onResponseGenerated: (response: string) => void;
  generatedResponse: string;
  isGenerating: boolean;
  setIsGenerating: (generating: boolean) => void;
  models: Model[];
  campaignQueue: string[];
  onCampaignDone: (finishedCampaignId: string) => void;
}

const EmailInterface = ({
  connectedCampaigns,
  activeCampaignId,
  setActiveCampaignId,
  onResponseGenerated,
  generatedResponse,
  isGenerating,
  setIsGenerating,
  models,
  campaignQueue,
  onCampaignDone
}: EmailInterfaceProps) => {
  const [isStarted, setIsStarted] = useState(false);
  const [currentEmail, setCurrentEmail] = useState<CustomerEmail | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatMessage[]>([]);
  const [isPaused, setIsPaused] = useState(false);
  const [currentEmailId, setCurrentEmailId] = useState<string | null>(null);
  const [editingMessageId, setEditingMessageId] = useState<string | null>(null);
  const [editingContent, setEditingContent] = useState('');
  const [showSentEmails, setShowSentEmails] = useState(false);
  const [sentEmails, setSentEmails] = useState<SentEmail[]>([]);
  const [loadingSentEmails, setLoadingSentEmails] = useState(false);
  const [isWaitingForCompletion, setIsWaitingForCompletion] = useState(false);
  const chatEndRef = useRef<HTMLDivElement>(null);
  const chatContainerRef = useRef<HTMLDivElement>(null);
  const textareaRef = useRef<HTMLDivElement>(null);
  const [autoSendTimer, setAutoSendTimer] = useState<NodeJS.Timeout | null>(null);
  const [autoSendCountdown, setAutoSendCountdown] = useState<number | null>(null);
  const [pendingSendEmailId, setPendingSendEmailId] = useState<string | null>(null);
  const [pendingSendContent, setPendingSendContent] = useState<string>('');
  const [autoSendDisabled, setAutoSendDisabled] = useState(false);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [chatHistory]);

  // Focus contenteditable when editing starts
  useEffect(() => {
    if (textareaRef.current && editingMessageId) {
      textareaRef.current.focus();
      // Place cursor at the end
      const range = document.createRange();
      const selection = window.getSelection();
      range.selectNodeContents(textareaRef.current);
      range.collapse(false);
      selection?.removeAllRanges();
      selection?.addRange(range);
    }
  }, [editingMessageId]);

  // Check if current email conversation is completed and fetch next email
  useEffect(() => {
    if (isStarted && !isPaused && !isGenerating && !isWaitingForCompletion && currentEmailId) {
      const currentConversation = chatHistory.filter(msg => msg.emailId === currentEmailId);
      const hasCustomerMessage = currentConversation.some(msg => msg.type === 'customer');
      const hasAIResponse = currentConversation.some(msg => msg.type === 'ai');
      
      // If we have both customer email and AI response, mark as completed and fetch next
      if (hasCustomerMessage && hasAIResponse) {
        // Mark the conversation as completed
        setChatHistory(prev => 
          prev.map(msg => 
            msg.emailId === currentEmailId 
              ? { ...msg, isCompleted: true }
              : msg
          )
        );
        
        // Wait a moment for user to potentially edit, then fetch next email
        setTimeout(() => {
          if (!isPaused) {
            fetchNextEmail();
          }
        }, 2000); // 2 second delay to allow for edits
        
        setIsWaitingForCompletion(true);
      }
    }
  }, [chatHistory, currentEmailId, isStarted, isPaused, isGenerating, isWaitingForCompletion]);

  useEffect(() => {
    // Only auto-start if activeCampaignId is set, but do NOT clear chat history
    if (activeCampaignId) {
      setIsStarted(true);
      setIsPaused(false);
      setIsWaitingForCompletion(false);
      fetchNextEmailByCampaign(activeCampaignId);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [activeCampaignId]);

  // Start 1-minute timer after AI response is generated
  useEffect(() => {
    // Always find the latest unsent AI message
    const latestAI = chatHistory.slice().reverse().find(msg => msg.type === 'ai' && msg.emailId && !msg.content.includes('✅ Sent to customer'));
    // If editing, pause/cancel the timer
    if (editingMessageId) {
      if (autoSendTimer) clearInterval(autoSendTimer);
      setAutoSendDisabled(true);
      return;
    }
    // If there is a new unsent AI message, start/restart the timer
    if (latestAI && latestAI.emailId !== pendingSendEmailId) {
      if (autoSendTimer) clearInterval(autoSendTimer);
      setPendingSendEmailId(latestAI.emailId!);
      setPendingSendContent(latestAI.content);
      setAutoSendCountdown(60);
      setAutoSendDisabled(false);
      const timer = setInterval(() => {
        setAutoSendCountdown(prev => {
          if (prev === null) return null;
          if (prev <= 1) {
            clearInterval(timer);
            handleAutoSend(latestAI.emailId!, latestAI.content);
            return 0;
          }
          return prev - 1;
        });
      }, 1000);
      setAutoSendTimer(timer);
    }
    // If there is no unsent AI message, clear the timer
    if (!latestAI && autoSendTimer) {
      clearInterval(autoSendTimer);
      setAutoSendTimer(null);
      setAutoSendCountdown(null);
      setPendingSendEmailId(null);
      setPendingSendContent('');
      setAutoSendDisabled(true);
    }
    // Cleanup on unmount
    return () => {
      if (autoSendTimer) clearInterval(autoSendTimer);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [chatHistory, editingMessageId]);

  // Auto-send handler
  const handleAutoSend = async (emailId: string, content: string) => {
    setAutoSendDisabled(true);
    if (autoSendTimer) clearInterval(autoSendTimer);
    await handleSendEmail(emailId, content);
    setPendingSendEmailId(null);
    setPendingSendContent('');
    setAutoSendCountdown(null);
  };

  // Manual send handler
  const handleManualSend = async (emailId: string, content: string) => {
    setAutoSendDisabled(true);
    if (autoSendTimer) clearInterval(autoSendTimer);
    await handleSendEmail(emailId, content);
    setPendingSendEmailId(null);
    setPendingSendContent('');
    setAutoSendCountdown(null);
  };

  // Fetch next unresponded email for a campaign
  const fetchNextEmailByCampaign = async (campaignId: string) => {
    try {
      const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';
      const response = await fetch(`${backendUrl}/api/unresponded-emails-by-campaign?campaignId=${campaignId}`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      const data = await response.json();
      if (data.email) {
        // If the email is the same as the current one, do not re-add
        if (data.email.id === currentEmailId) {
          // Already showing this email, do nothing
          return;
        }
        setCurrentEmail(data.email);
        setCurrentEmailId(data.email.id);
        setIsWaitingForCompletion(false);
        // Add customer email to chat history
        const customerMessage: ChatMessage = {
          id: `customer-${Date.now()}`,
          type: 'customer',
          content: data.email.email_body,
          subject: data.email.subject,
          timestamp: new Date().toISOString(),
          emailId: data.email.id,
          isCompleted: false
        };
        setChatHistory(prev => [...prev, customerMessage]);
        toast.success('New customer email loaded');
        // Automatically trigger response generation
        await generateResponseForEmail(data.email);
      } else {
        // Do NOT clear chat history when no more emails
        setCurrentEmail(null);
        setCurrentEmailId(null);
        setIsWaitingForCompletion(false);
        toast.info('No more unresponded emails available for this campaign');
        // Notify parent to move to next campaign in queue
        if (campaignId) onCampaignDone(campaignId);
      }
    } catch (error) {
      console.error('Error fetching email:', error);
      toast.error('Failed to fetch customer email');
      setIsWaitingForCompletion(false);
    }
  };

  // Replace fetchNextEmail with fetchNextEmailByCampaign if campaignId is set
  const fetchNextEmail = async () => {
    if (activeCampaignId) {
      await fetchNextEmailByCampaign(activeCampaignId);
      return;
    }
    // fallback: do nothing if no campaignId
    setCurrentEmail(null);
    setCurrentEmailId(null);
    setIsWaitingForCompletion(false);
    toast.info('No campaign connected.');
  };

  const generateResponseForEmail = async (email: CustomerEmail) => {
    if (isGenerating) return;

    setIsGenerating(true);

    try {
      // Find the model for the active campaign
      const campaign = connectedCampaigns.find(c => c.campaignId === activeCampaignId);
      const modelId = campaign ? campaign.model.id : models[0].id;
      const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';
      const response = await fetch(`${backendUrl}/api/process-customer-email`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          model: modelId,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data: EmailResponse = await response.json();

      if (!data || !data.ai_response) {
        throw new Error('Invalid response from backend - missing ai_response'); // ...existing code...
      }

      console.log('Generated AI response:', data.ai_response);

      // Ensure we have a proper string response
      let responseString = '';
      if (data.ai_response) {
        if (typeof data.ai_response === 'string') {
          responseString = data.ai_response;
        } else {
          responseString = JSON.stringify(data.ai_response, null, 2);
        }
      } else {
        responseString = 'No response generated';
      }

      // Add AI response to chat history
      const aiMessage: ChatMessage = {
        id: `ai-${Date.now()}`,
        type: 'ai',
        content: responseString,
        timestamp: new Date().toISOString(),
        emailId: email.id,
        isCompleted: false
      };
      
      setChatHistory(prev => [...prev, aiMessage]);
      onResponseGenerated(responseString);
      toast.success('Response generated successfully!');
    } catch (error) {
      console.error('Error generating response:', error);
      toast.error('Failed to generate AI response');
    } finally {
      setIsGenerating(false);
    }
  };

  const handleStart = () => {
    setIsStarted(true);
    setIsPaused(false);
    setIsWaitingForCompletion(false);
    fetchNextEmail();
    toast.success('Email processing started!');
  };

  const handlePause = () => {
    setIsPaused(true);
    setIsWaitingForCompletion(false);
    toast.info('Email processing paused');
  };

  const handleResume = () => {
    setIsPaused(false);
    if (!currentEmailId) {
      fetchNextEmail();
    }
    toast.success('Email processing resumed!');
  };

  const handleStop = () => {
    setIsStarted(false);
    setIsPaused(false);
    setCurrentEmail(null);
    setCurrentEmailId(null);
    setIsWaitingForCompletion(false);
    toast.info('Email processing stopped');
  };

  const handleClearChat = () => {
    setChatHistory([]);
    setCurrentEmail(null);
    setCurrentEmailId(null);
    setEditingMessageId(null);
    setEditingContent('');
    setIsWaitingForCompletion(false);
    onResponseGenerated('');
    toast.success('Chat history cleared');
  };

  const handleViewSentEmails = async () => {
    setLoadingSentEmails(true);
    try {
      const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';
      const response = await fetch(`${backendUrl}/api/sent-emails`);
      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }
      
      const data = await response.json();
      setSentEmails(data.sent_emails || []);
      setShowSentEmails(true);
      toast.success(`Loaded ${data.total_sent} sent emails`);
    } catch (error) {
      console.error('Error fetching sent emails:', error);
      toast.error('Failed to load sent emails');
    } finally {
      setLoadingSentEmails(false);
    }
  };

  const handleEditMessage = (messageId: string, content: string) => {
    setEditingMessageId(messageId);
    setEditingContent(content);
    // If editing the pending send, update the pending content
    if (pendingSendEmailId && messageId === chatHistory.find(msg => msg.emailId === pendingSendEmailId && msg.type === 'ai')?.id) {
      setPendingSendContent(content);
    }
  };

  const handleSaveEdit = () => {
    if (editingMessageId && editingContent.trim()) {
      setChatHistory(prev => 
        prev.map(msg => 
          msg.id === editingMessageId 
            ? { ...msg, content: editingContent, isEditing: false }
            : msg
        )
      );
      // If editing the pending send, update the pending content
      if (pendingSendEmailId && editingMessageId === chatHistory.find(msg => msg.emailId === pendingSendEmailId && msg.type === 'ai')?.id) {
        setPendingSendContent(editingContent);
      }
      setEditingMessageId(null);
      setEditingContent('');
      toast.success('Message updated!');
      // Resume auto-send timer
      setAutoSendDisabled(false);
    }
  };

  const handleCancelEdit = () => {
    setEditingMessageId(null);
    setEditingContent('');
    // Resume auto-send timer
    setAutoSendDisabled(false);
  };

  const handleCopyMessage = (content: string) => {
    navigator.clipboard.writeText(content);
    toast.success('Message copied to clipboard!');
  };

  const handleSendEmail = async (emailId: string, content: string) => {
    if (!emailId || !content.trim()) {
      toast.error('No email to send or response is empty.');
      return;
    }

    try {
      const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';
      const response = await fetch(`${backendUrl}/api/send-email`, {
        method: 'POST',
        headers: {
          'Content-Type': 'application/json',
        },
        body: JSON.stringify({
          email_id: emailId,
          response_content: content,
        }),
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const data = await response.json();
      toast.success('Email sent successfully!');
      
      // Mark the message as sent in chat history
      setChatHistory(prev => 
        prev.map(msg => 
          msg.emailId === emailId && msg.type === 'ai'
            ? { ...msg, content: `${msg.content}\n\n✅ Sent to customer` }
            : msg
        )
      );

      // After sending, fetch the next unresponded email for the active campaign
      setTimeout(() => {
        if (activeCampaignId) fetchNextEmailByCampaign(activeCampaignId);
      }, 500); // small delay to ensure backend updates // ...existing code...
    } catch (error) {
      console.error('Error sending email:', error);
      toast.error('Failed to send email. Please try again.');
    }
  };

  const renderMessageContent = (content: string) => {
    return <div className="whitespace-pre-wrap">{content}</div>;
  };

  if (!isStarted) {
    return (
      <div className="flex flex-col items-center justify-center h-full min-h-[600px] bg-slate-50">
        <div className="text-center space-y-6">
          <div className="w-24 h-24 bg-gradient-to-r from-blue-600 to-purple-600 rounded-full flex items-center justify-center mx-auto">
            <Play className="w-12 h-12 text-white ml-1" />
          </div>
          <div>
            <h2 className="text-2xl font-bold text-slate-800 mb-2">Start Email Processing</h2>
            <p className="text-slate-600 max-w-md">
              Click the Start button to begin automatically processing customer emails. 
              The system will fetch unresponded emails and generate AI responses sequentially.
            </p>
          </div>
          <Button
            onClick={handleStart}
            size="lg"
            className="bg-gradient-to-r from-blue-600 to-purple-600 hover:from-blue-700 hover:to-purple-700 px-8 py-3"
          >
            <Play className="mr-2 h-5 w-5" />
            Start Processing
          </Button>
        </div>
      </div>
    );
  }

  return (
    <div className="relative flex flex-col h-full min-h-[600px]">
      {/* Control Bar */}
      <div className="bg-white border-b px-4 py-3 flex items-center justify-between">
        <div className="flex items-center space-x-2">
          <div className={`w-3 h-3 rounded-full ${isPaused ? 'bg-yellow-500' : 'bg-green-500'}`}></div>
          <span className="text-sm font-medium text-slate-700">
            {isPaused ? 'Paused' : 'Processing'} - {connectedCampaigns.find(c => c.campaignId === activeCampaignId)?.model.name}
          </span>
          {isWaitingForCompletion && (
            <span className="text-xs text-blue-600 bg-blue-50 px-2 py-1 rounded">
              Waiting for completion...
            </span>
          )}
        </div>
        <div className="flex items-center space-x-2">
          {isPaused ? (
            <Button onClick={handleResume} size="sm" variant="outline">
              <Play className="h-4 w-4 mr-1" />
              Resume
            </Button>
          ) : (
            <Button onClick={handlePause} size="sm" variant="outline">
              <Pause className="h-4 w-4 mr-1" />
              Pause
            </Button>
          )}
          
          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button size="sm" variant="outline">
                Stop
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Stop Email Processing</AlertDialogTitle>
                <AlertDialogDescription>
                  Are you sure you want to stop fetching customer emails? This will pause the automated process but keep your current chat history.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction onClick={handleStop}>Stop Processing</AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>

          <Button
            size="sm"
            variant="outline"
            onClick={handleViewSentEmails}
            disabled={loadingSentEmails}
          >
            <Mail className="h-4 w-4 mr-1" />
            {loadingSentEmails ? 'Loading...' : 'Sent Emails'}
          </Button>

          <AlertDialog>
            <AlertDialogTrigger asChild>
              <Button size="sm" variant="outline" className="text-red-600 hover:text-red-700">
                <Trash2 className="h-4 w-4 mr-1" />
                Clear All
              </Button>
            </AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader>
                <AlertDialogTitle>Clear Chat History</AlertDialogTitle>
                <AlertDialogDescription>
                  Are you sure you want to clear all chat history? This action cannot be undone and will reset the entire interface.
                </AlertDialogDescription>
              </AlertDialogHeader>
              <AlertDialogFooter>
                <AlertDialogCancel>Cancel</AlertDialogCancel>
                <AlertDialogAction onClick={handleClearChat} className="bg-red-600 hover:bg-red-700">
                  Clear Everything
                </AlertDialogAction>
              </AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        </div>
      </div>

      {/* Chat Area */}
      <div 
        ref={chatContainerRef}
        className="flex-1 overflow-y-auto bg-slate-50 p-4 space-y-4"
        style={{ maxHeight: 'calc(100vh - 200px)' }}
      >
        {chatHistory.length === 0 ? (
          <div className="flex items-center justify-center h-full text-slate-500">
            <div className="text-center">
              <RefreshCw className="w-8 h-8 mx-auto mb-2 animate-spin" />
              <p>Loading customer emails...</p>
            </div>
          </div>
        ) : (
          chatHistory.map((message) => (
            <div
              key={message.id}
              className={`flex ${message.type === 'customer' ? 'justify-start' : 'justify-end'}`}
            >
              <div className={`max-w-[70%] rounded-lg p-4 shadow-sm ${
                message.type === 'customer' 
                  ? 'bg-white border border-slate-200' 
                  : 'bg-blue-600 text-white'
              }`}>
                {message.type === 'customer' && message.subject && (
                  <div className="mb-2">
                    <h4 className="font-semibold text-slate-800 text-sm">Subject: {message.subject}</h4>
                  </div>
                )}
                
                <div className="space-y-3">
                  {editingMessageId === message.id ? (
                    <div className="relative w-full">
                      <div
                        ref={textareaRef}
                        contentEditable
                        suppressContentEditableWarning
                        onInput={(e) => setEditingContent(e.currentTarget.textContent || '')}
                        onKeyDown={(e) => {
                          if (e.key === 'Enter' && !e.shiftKey) {
                            e.preventDefault();
                            handleSaveEdit();
                          }
                          if (e.key === 'Escape') {
                            handleCancelEdit();
                          }
                        }}
                        className="w-full text-sm leading-relaxed min-h-[1.5rem] text-white bg-transparent border-0 outline-none focus:ring-0 p-0 whitespace-pre-wrap break-words"
                        style={{
                          fontFamily: 'inherit',
                          fontSize: 'inherit',
                          lineHeight: 'inherit'
                        }}
                      >
                        {editingContent}
                      </div>
                      <div className="flex gap-2 mt-2">
                        <Button 
                          size="sm" 
                          onClick={handleSaveEdit} 
                          className="bg-green-600 hover:bg-green-700 h-6 px-2"
                        >
                          <Check className="h-3 w-3 mr-1" />
                          Save
                        </Button>
                        <Button 
                          size="sm" 
                          variant="outline" 
                          onClick={handleCancelEdit}
                          className="h-6 px-2"
                        >
                          <XIcon className="h-3 w-3 mr-1" />
                          Cancel
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <div className="text-sm leading-relaxed w-full">
                      {renderMessageContent(message.content)}
                    </div>
                  )}
                  
                  <div className="flex items-center justify-between text-xs opacity-70">
                    <span>{new Date(message.timestamp).toLocaleTimeString()}</span>
                    
                    <div className="flex gap-1">
                      {message.type === 'ai' && message.emailId && (
                        <>
                          {pendingSendEmailId === message.emailId && autoSendCountdown !== null && !autoSendDisabled ? (
                            <>
                              <Button
                                size="sm"
                                variant="ghost"
                                onClick={() => handleManualSend(message.emailId!, pendingSendContent)}
                                className="h-6 px-2 text-xs"
                                disabled={autoSendDisabled}
                              >
                                <Send className="h-3 w-3 mr-1" />
                                Send ({autoSendCountdown}s)
                              </Button>
                              <span className="ml-2 text-xs text-orange-600">Auto-send in {autoSendCountdown}s</span>
                            </>
                          ) : (
                            <Button
                              size="sm"
                              variant="ghost"
                              onClick={() => handleSendEmail(message.emailId!, message.content)}
                              className="h-6 px-2 text-xs"
                              disabled={autoSendDisabled || message.content.includes('✅ Sent to customer')}
                            >
                              <Send className="h-3 w-3 mr-1" />
                              Send
                            </Button>
                          )}
                        </>
                      )}
                      {message.type === 'ai' && editingMessageId !== message.id && (
                        <Button
                          size="sm"
                          variant="ghost"
                          onClick={() => handleEditMessage(message.id, message.content)}
                          className="h-6 px-2 text-xs"
                        >
                          <Edit3 className="h-3 w-3 mr-1" />
                          Edit
                        </Button>
                      )}
                      <Button
                        size="sm"
                        variant="ghost"
                        onClick={() => handleCopyMessage(message.content)}
                        className="h-6 px-2 text-xs"
                      >
                        <Copy className="h-3 w-3" />
                      </Button>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          ))
        )}
        
        {isGenerating && (
          <div className="flex justify-end">
            <div className="bg-blue-600 text-white rounded-lg p-4 max-w-[70%]">
              <div className="flex items-center space-x-2">
                <RefreshCw className="w-4 h-4 animate-spin" />
                <span>Generating response...</span>
              </div>
            </div>
          </div>
        )}
        
        <div ref={chatEndRef} />
      </div>

      {/* Sent Emails Modal */}
      {showSentEmails && (
        <div className="fixed inset-0 bg-black bg-opacity-50 flex items-center justify-center z-50">
          <div className="bg-white rounded-lg w-11/12 h-5/6 max-w-4xl flex flex-col">
            <div className="flex items-center justify-between p-4 border-b">
              <h2 className="text-xl font-semibold">Sent Emails ({sentEmails.length})</h2>
              <Button
                variant="ghost"
                size="sm"
                onClick={() => setShowSentEmails(false)}
              >
                <X className="h-5 w-5" />
              </Button>
            </div>
            
            <div className="flex-1 overflow-y-auto p-4">
              {sentEmails.length === 0 ? (
                <div className="text-center text-slate-500 py-8">
                  <Mail className="w-12 h-12 mx-auto mb-4 opacity-50" />
                  <p>No sent emails found</p>
                </div>
              ) : (
                <div className="space-y-4">
                  {sentEmails.map((email) => (
                    <div key={email.id} className="border rounded-lg p-4 bg-slate-50">
                      <div className="flex items-center justify-between mb-2">
                        <h3 className="font-semibold text-slate-800">{email.subject}</h3>
                        <span className="text-xs text-slate-500">
                          Sent: {new Date(email.sent_at).toLocaleString()}
                        </span>
                      </div>
                      
                      <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                        <div>
                          <h4 className="font-medium text-slate-700 mb-1">Customer Email:</h4>
                          <div className="bg-white p-3 rounded border text-slate-600 whitespace-pre-wrap max-h-32 overflow-y-auto">
                            {email.customer_email}
                          </div>
                        </div>
                        
                        <div>
                          <h4 className="font-medium text-slate-700 mb-1">AI Response:</h4>
                          <div className="bg-blue-50 p-3 rounded border text-slate-600 whitespace-pre-wrap max-h-32 overflow-y-auto">
                            {email.ai_response}
                          </div>
                        </div>
                      </div>
                      
                      <div className="flex items-center justify-between mt-3 text-xs text-slate-500">
                        <div className="flex gap-4">
                          <span>Model: {email.model_used}</span>
                          <span>Response Time: {email.response_time}s</span>
                          <span>Accuracy: {email.accuracy}/5</span>
                        </div>
                        <span className="bg-green-100 text-green-800 px-2 py-1 rounded">
                          ✅ Sent
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
};

export default EmailInterface;