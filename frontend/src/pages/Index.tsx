import { useState, useEffect } from 'react';
import Header from '@/components/Header';
import Footer from '@/components/Footer';
import ModelSelector from '@/components/ModelSelector';
import EmailInterface from '@/components/EmailInterface';
import ModelDetails from '@/components/ModelDetails';

const Index = () => {
  // Remove backend fetching and hardcode the models array
  const models = [
    {
      id: 'Qwen/Qwen2.5-1.5B-Instruct',
      name: 'Qwen2.5-1.5B-Instruct',
      description: `Qwen2.5-1.5B-Instruct is a compact, instruction-tuned language model from Alibaba's Qwen family. It supports multilingual tasks, excels at instruction following, and is optimized for efficiency and broad compatibility. With 1.5 billion parameters, it is suitable for chat, summarization, and code generation in resource-constrained environments.`,
      parameters: '1.5B',
      size: '2.9GB',
      tensorType: 'bfloat16',
      contextLength: '32K',
      license: 'Apache 2.0',
      performance: 'Balanced performance for most tasks.',
    },
    {
      id: 'HuggingFaceTB/SmolLM2-1.7B',
      name: 'SmolLM2-1.7B',
      description: `SmolLM2-1.7B is a state-of-the-art small language model designed for high efficiency and strong performance in local and edge deployments. Trained on 11T tokens with advanced data curation, it excels at instruction following, reasoning, and code generation, and is ideal for on-device and mobile applications.`,
      parameters: '1.7B',
      size: '3.2GB',
      tensorType: 'bfloat16',
      contextLength: '8K',
      license: 'Apache 2.0',
      performance: 'Excellent for on-device and mobile inference.',
    },
    {
      id: 'meta-llama/Llama-3.2-1B-Instruct',
      name: 'Meta Llama 3.2 1B Instruct',
      description: `Meta Llama 3.2 1B Instruct is a multilingual, instruction-tuned model from Meta, optimized for assistant-like chat, summarization, and retrieval. With 1.23B parameters, it is designed for fast, efficient inference on mobile and edge devices, supporting 8+ languages and a 128K context window.`,
      parameters: '1.23B',
      size: '2.1GB',
      tensorType: 'bfloat16',
      contextLength: '128K',
      license: 'Llama 3.2 Community License',
      performance: 'Fast, efficient, and multilingual.',
    },
    {
      id: 'TinyLlama/TinyLlama-1.1B-Chat-v1.0',
      name: 'TinyLlama-1.1B-Chat-v1.0',
      description: `TinyLlama-1.1B-Chat-v1.0 is a highly efficient, compact chat model based on the Llama 2 architecture. Trained on 3T tokens and fine-tuned for dialogue, it is ideal for resource-constrained environments, edge devices, and fast, low-cost text generation.`,
      parameters: '1.1B',
      size: '1.1GB',
      tensorType: 'bfloat16',
      contextLength: '2K',
      license: 'Apache 2.0',
      performance: 'Optimized for speed and low resource usage.',
    },
  ];

  const [selectedModel, setSelectedModel] = useState<any>(models[2]); // Default to Llama 3.2
  const [generatedResponse, setGeneratedResponse] = useState('');
  const [isGenerating, setIsGenerating] = useState(false);
  // Multi-campaign: { campaignId: string, model: Model }
  const [connectedCampaigns, setConnectedCampaigns] = useState<{ campaignId: string, model: any }[]>([]);
  // For EmailInterface: track which campaign is currently being processed (optional, could be first in list)
  const [activeCampaignId, setActiveCampaignId] = useState<string | null>(null);
  const [campaignQueue, setCampaignQueue] = useState<string[]>([]); // queue of campaignIds

  const handleModelSelect = (model: any) => {
    setSelectedModel(model);
  };

  const handleResponseGenerated = (response: string) => {
    setGeneratedResponse(response);
  };

  // Add or update campaign connection
  const handleConnectCampaign = (campaignId: string) => {
    setConnectedCampaigns(prev => {
      // If already connected, update model
      const exists = prev.find(c => c.campaignId === campaignId);
      if (exists) {
        return prev.map(c => c.campaignId === campaignId ? { ...c, model: selectedModel } : c);
      }
      // Add new at the top
      return [{ campaignId, model: selectedModel }, ...prev];
    });
    setCampaignQueue(prev => {
      // If nothing is active, set as active and queue
      if (!activeCampaignId) {
        setActiveCampaignId(campaignId);
        return [campaignId];
      }
      // If already in queue, do not add again
      if (prev.includes(campaignId)) return prev;
      return [...prev, campaignId];
    });
  };

  // When a campaign finishes all emails, move to next in queue
  const handleCampaignDone = (finishedCampaignId: string) => {
    setCampaignQueue(prev => {
      const idx = prev.indexOf(finishedCampaignId);
      if (idx === -1) return prev;
      const newQueue = prev.filter(id => id !== finishedCampaignId);
      setActiveCampaignId(newQueue.length > 0 ? newQueue[0] : null);
      return newQueue;
    });
  };

  // Edit model for a campaign
  const handleEditCampaignModel = (campaignId: string, newModel: any) => {
    setConnectedCampaigns(prev => prev.map(c => c.campaignId === campaignId ? { ...c, model: newModel } : c));
  };

  // Disconnect campaign: remove from connectedCampaigns and queue
  const handleDisconnectCampaign = (campaignId: string) => {
    setConnectedCampaigns(prev => prev.filter(c => c.campaignId !== campaignId));
    setCampaignQueue(prev => prev.filter(id => id !== campaignId));
    setActiveCampaignId(prev => prev === campaignId ? (campaignQueue.filter(id => id !== campaignId)[0] || null) : prev);
  };

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-50 to-blue-50 flex flex-col">
      <Header />
      <main className="flex-1 flex">
        {/* Left Sidebar - Model Selection (20%) */}
        <div className="w-1/5 bg-white border-r border-slate-200 shadow-sm">
          <ModelSelector 
            models={models}
            selectedModel={selectedModel}
            onModelSelect={handleModelSelect}
          />
        </div>
        {/* Center Panel - Email Interface (60%) */}
        <div className="w-3/5 bg-white">
          <EmailInterface
            // Pass the mapping and active campaign
            connectedCampaigns={connectedCampaigns}
            activeCampaignId={activeCampaignId}
            setActiveCampaignId={setActiveCampaignId}
            onResponseGenerated={handleResponseGenerated}
            generatedResponse={generatedResponse}
            isGenerating={isGenerating}
            setIsGenerating={setIsGenerating}
            models={models}
            campaignQueue={campaignQueue}
            onCampaignDone={handleCampaignDone}
          />
        </div>
        {/* Right Sidebar - Model Details & FAQ Upload (25%) */}
        <div className="w-1/4 bg-white border-l border-slate-200 shadow-sm">
          <ModelDetails
            selectedModel={selectedModel}
            onCampaignConnect={handleConnectCampaign}
            connectedCampaigns={connectedCampaigns}
            onEditCampaignModel={handleEditCampaignModel}
            onDisconnectCampaign={handleDisconnectCampaign}
            models={models}
          />
        </div>
      </main>
      <Footer />
    </div>
  );
};

export default Index;
