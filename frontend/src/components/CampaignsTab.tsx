import { useEffect, useState } from 'react';
import { Card, CardHeader, CardTitle, CardContent } from '@/components/ui/card';
import { Input } from '@/components/ui/input';
import { Button } from '@/components/ui/button';
import { toast } from 'sonner';

async function validateCampaignId(campaignId: string): Promise<boolean> {
  try {
    const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';
    const resp = await fetch(`${backendUrl}/api/campaigns`);
    if (!resp.ok) return false;
    const campaigns = await resp.json();
    return campaigns.some((c: any) => c.campaignid === campaignId);
  } catch {
    return false;
  }
}

interface Campaign {
  campaignid: string;
  title: string;
  description: string;
  sector: string;
}

interface CampaignsTabProps {
  onConnect?: (campaignId: string) => void;
  connectedCampaigns: { campaignId: string; model: any }[];
  onEditCampaignModel: (campaignId: string, newModel: any) => void;
  onDisconnectCampaign: (campaignId: string) => void;
  models: any[];
}

const CampaignsTab = ({ onConnect, connectedCampaigns, onEditCampaignModel, onDisconnectCampaign, models }: CampaignsTabProps) => {
  const [campaignIdInput, setCampaignIdInput] = useState('');
  const [editingCampaignId, setEditingCampaignId] = useState<string | null>(null);
  const [editModelId, setEditModelId] = useState<string>('');

  const handleConnect = async () => {
    const id = campaignIdInput.trim();
    if (!/^\d{4}$/.test(id)) {
      toast.error('Please enter a valid 4-digit campaign ID');
      return;
    }
    if (connectedCampaigns.some(c => c.campaignId === id)) {
      toast.error('Campaign already connected');
      return;
    }
    // Validate campaignId exists in backend // ...existing code...
    const exists = await validateCampaignId(id);
    if (!exists) {
      toast.error('Campaign ID does not exist. Please enter a valid campaign.');
      return;
    }
    if (onConnect) onConnect(id);
    setCampaignIdInput('');
    toast.success(`Campaign ${id} connected with selected model`);
  };

  const handleEdit = (campaignId: string, currentModelId: string) => {
    setEditingCampaignId(campaignId);
    setEditModelId(currentModelId);
  };

  const handleEditSave = (campaignId: string) => {
    const newModel = models.find(m => m.id === editModelId);
    if (newModel) {
      onEditCampaignModel(campaignId, newModel);
      toast.success(`Model updated for campaign ${campaignId}`);
    }
    setEditingCampaignId(null);
    setEditModelId('');
  };

  const handleEditCancel = () => {
    setEditingCampaignId(null);
    setEditModelId('');
  };

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <CardTitle>Connect to Campaign</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="mb-2 text-xs text-slate-500">
            Please select the model to generate responses before connecting a campaign.
          </div>
          <div className="flex gap-2 items-center mb-2">
            <Input
              placeholder="Enter 4-digit Campaign ID"
              value={campaignIdInput}
              onChange={e => setCampaignIdInput(e.target.value)}
              maxLength={4}
              className="w-32"
              disabled={false}
            />
           <Button onClick={handleConnect} disabled={!campaignIdInput.trim()}>
             Connect
           </Button>
          </div>
         {/* Connected campaigns list */}
         <div className="space-y-2 mt-4">
           {connectedCampaigns.length === 0 && (
             <div className="text-xs text-slate-400">No campaigns connected.</div>
           )}
           {connectedCampaigns.map((c, idx) => (
             <div key={c.campaignId} className="border rounded p-2 flex flex-col bg-slate-50">
               <div className="flex items-center justify-between">
                 <div>
                   <span className="font-semibold text-slate-700">Campaign {c.campaignId}</span>
                   <span className="ml-2 text-xs text-slate-500">Model: {c.model.name}</span>
                 </div>
                 <div className="flex gap-2">
                   {editingCampaignId === c.campaignId ? (
                     <>
                       <select
                         className="border rounded px-2 py-1 text-xs"
                         value={editModelId}
                         onChange={e => setEditModelId(e.target.value)}
                       >
                         {models.map(m => (
                           <option key={m.id} value={m.id}>{m.name}</option>
                         ))}
                       </select>
                       <Button size="sm" variant="outline" onClick={() => handleEditSave(c.campaignId)}>
                         Save
                       </Button>
                       <Button size="sm" variant="ghost" onClick={handleEditCancel}>
                         Cancel
                       </Button>
                     </>
                   ) : (
                     <>
                       <Button size="sm" variant="outline" onClick={() => handleEdit(c.campaignId, c.model.id)}>
                         Edit
                       </Button>
                       <Button size="sm" variant="destructive" onClick={() => onDisconnectCampaign(c.campaignId)}>
                         Disconnect
                       </Button>
                     </>
                   )}
                 </div>
               </div>
               <div className="text-green-700 text-xs mt-1">
                 Campaign {c.campaignId} connected with model {c.model.name}
               </div>
             </div>
           ))}
         </div>
        </CardContent>
      </Card>
      {/*
      <Card>
        <CardHeader>
          <CardTitle>Add New Campaign</CardTitle>
        </CardHeader>
        <CardContent>
          <form className="space-y-3" onSubmit={handleSubmit}>
            <Input
              name="title"
              placeholder="Campaign Title"
              value={form.title}
              onChange={handleInput}
              disabled={submitting}
              required
            />
            <Input
              name="sector"
              placeholder="Sector (e.g. healthcare, banking)"
              value={form.sector}
              onChange={handleInput}
              disabled={submitting}
              required
            />
            <textarea
              name="description"
              placeholder="Campaign Description"
              value={form.description}
              onChange={handleInput}
              className="w-full border rounded p-2 min-h-[60px] text-sm"
              disabled={submitting}
              required
            />
            <Button type="submit" className="w-full" disabled={submitting}>
              {submitting ? 'Adding...' : 'Add Campaign'}
            </Button>
          </form>
        </CardContent>
      </Card>
      <Card>
        <CardHeader>
          <CardTitle>All Campaigns</CardTitle>
        </CardHeader>
        <CardContent>
          {loading ? (
            <div className="text-sm text-slate-500">Loading campaigns...</div>
          ) : campaigns.length === 0 ? (
            <div className="text-sm text-slate-500">No campaigns found.</div>
          ) : (
            <ul className="space-y-4 max-h-64 overflow-y-auto">
              {campaigns.map((c) => (
                <li key={c.campaignid} className="border-b pb-2 last:border-b-0">
                  <div className="font-medium text-slate-800">{c.title}</div>
                  <div className="text-xs text-slate-500 mb-1">Sector: {c.sector}</div>
                  <div className="text-sm text-slate-700 whitespace-pre-line">{c.description}</div>
                  <div className="text-xs text-slate-400 mt-1">ID: {c.campaignid}</div>
                </li>
              ))}
            </ul>
          )}
        </CardContent>
      </Card>
      */}
    </div>
  );
};

export default CampaignsTab; 