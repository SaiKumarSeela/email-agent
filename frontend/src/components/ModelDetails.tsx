import { useState } from 'react';
import { Upload, Globe, FileText, Database, ExternalLink } from 'lucide-react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { toast } from 'sonner';
import CampaignsTab from './CampaignsTab';

interface Model {
  id: string;
  name: string;
  description: string;
  parameters: string;
  tensorType: string;
  size: string;
  performance: string;
}

interface ModelDetailsProps {
  selectedModel: Model;
  onCampaignConnect: (campaignId: string) => void;
  connectedCampaigns: { campaignId: string; model: Model }[];
  onEditCampaignModel: (campaignId: string, newModel: Model) => void;
  onDisconnectCampaign: (campaignId: string) => void;
  models: Model[];
}

const ModelDetails = ({ selectedModel, onCampaignConnect, connectedCampaigns, onEditCampaignModel, onDisconnectCampaign, models }: ModelDetailsProps) => {
  const [uploadFile, setUploadFile] = useState<File | null>(null);
  const [driveLink, setDriveLink] = useState('');
  const [websiteUrl, setWebsiteUrl] = useState('');
  const [isUploading, setIsUploading] = useState(false);
  const [connectedCampaignId, setConnectedCampaignId] = useState<string | null>(null);
  const backendUrl = import.meta.env.VITE_BACKEND_URL || 'http://localhost:8002';

  const handleFileUpload = async () => {
    if (!uploadFile) {
      toast.error('Please select a file to upload');
      return;
    }

    setIsUploading(true);
    const formData = new FormData();
    formData.append('file', uploadFile);

    try {
      const response = await fetch(`${backendUrl}/api/upload-faq-file`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Failed to upload file');
      }

      toast.success('FAQ file uploaded successfully!');
      setUploadFile(null);
    } catch (error) {
      console.error('Error uploading file:', error);
      toast.error('Failed to upload FAQ file');
    } finally {
      setIsUploading(false);
    }
  };

  const handleDriveLinkUpload = async () => {
    if (!driveLink.trim()) {
      toast.error('Please enter a Google Drive link');
      return;
    }

    setIsUploading(true);

    try {
      const formData = new FormData();
      formData.append('google_drive_link', driveLink);
      const response = await fetch(`${backendUrl}/api/upload-faq`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Failed to process Google Drive link');
      }

      toast.success('Google Drive FAQs processed successfully!');
      setDriveLink('');
    } catch (error) {
      console.error('Error processing drive link:', error);
      toast.error('Failed to process Google Drive link');
    } finally {
      setIsUploading(false);
    }
  };

  const handleWebsiteUpload = async () => {
    if (!websiteUrl.trim()) {
      toast.error('Please enter a website URL');
      return;
    }

    setIsUploading(true);

    try {
      const formData = new FormData();
      formData.append('website_link', websiteUrl);
      const response = await fetch(`${backendUrl}/api/upload-faq`, {
        method: 'POST',
        body: formData,
      });

      if (!response.ok) {
        throw new Error('Failed to scrape website');
      }

      toast.success('Website FAQs scraped and indexed successfully!');
      setWebsiteUrl('');
    } catch (error) {
      console.error('Error scraping website:', error);
      toast.error('Failed to scrape website FAQs');
    } finally {
      setIsUploading(false);
    }
  };

  return (
    <div className="p-6 h-full overflow-y-auto">
      <Tabs defaultValue="model-info" className="w-full">
        <TabsList className="grid w-full grid-cols-3 mb-6">
          <TabsTrigger value="model-info">Model Info</TabsTrigger>
          <TabsTrigger value="upload-faq">Upload FAQ</TabsTrigger>
          <TabsTrigger value="campaigns">Campaigns</TabsTrigger>
        </TabsList>

        <TabsContent value="model-info" className="space-y-4">
          <Card>
            <CardHeader>
              <CardTitle className="text-lg text-slate-800">{selectedModel.name}</CardTitle>
            </CardHeader>
            <CardContent className="space-y-4">
              <p className="text-sm text-slate-600 leading-relaxed">
                {selectedModel.description || 'This is a sample model for email response generation. It is optimized for balanced performance and low resource usage.'}
              </p>
              
              <div className="grid grid-cols-2 gap-4 text-sm">
                <div className="bg-slate-50 p-3 rounded">
                  <div className="font-medium text-slate-700">Parameters</div>
                  <div className="text-slate-600">{selectedModel.parameters || 'N/A'}</div>
                </div>
                <div className="bg-slate-50 p-3 rounded">
                  <div className="font-medium text-slate-700">Model Size</div>
                  <div className="text-slate-600">{selectedModel.size || 'N/A'}</div>
                </div>
                <div className="bg-slate-50 p-3 rounded">
                  <div className="font-medium text-slate-700">Tensor Type</div>
                  <div className="text-slate-600">{selectedModel.tensorType || 'N/A'}</div>
                </div>
                <div className="bg-slate-50 p-3 rounded">
                  <div className="font-medium text-slate-700">Status</div>
                  <div className="text-green-600 font-medium">Active</div>
                </div>
              </div>

              <div className="border-t pt-4">
                <h4 className="font-medium text-slate-700 mb-2">Performance</h4>
                <p className="text-sm text-slate-600 leading-relaxed">
                  {selectedModel.performance || 'Sample: Balanced performance for most tasks.'}
                </p>
              </div>

              <Button
                variant="outline"
                className="w-full"
                onClick={() => window.open('#', '_blank')}
              >
                <ExternalLink className="mr-2 h-4 w-4" />
                View Documentation
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="upload-faq" className="space-y-4">
          {/* File Upload */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center">
                <FileText className="mr-2 h-4 w-4" />
                Upload FAQ File
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <input
                type="file"
                accept=".csv,.xlsx,.xls"
                onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                className="hidden"
                id="faq-file-upload"
              />
              <label
                htmlFor="faq-file-upload"
                className="flex items-center justify-center w-full p-4 border border-dashed border-slate-300 rounded-lg cursor-pointer hover:bg-slate-50 transition-colors"
              >
                <div className="text-center">
                  <Upload className="mx-auto h-6 w-6 text-slate-400 mb-2" />
                  <p className="text-sm text-slate-600">
                    {uploadFile ? uploadFile.name : 'Click to select CSV/Excel file'}
                  </p>
                </div>
              </label>
              <Button
                onClick={handleFileUpload}
                disabled={!uploadFile || isUploading}
                className="w-full"
              >
                {isUploading ? 'Uploading...' : 'Upload FAQ File'}
              </Button>
            </CardContent>
          </Card>

          {/* Google Drive Link */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center">
                <Database className="mr-2 h-4 w-4" />
                Google Drive Link
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input
                value={driveLink}
                onChange={(e) => setDriveLink(e.target.value)}
                placeholder="https://drive.google.com/..."
                className="w-full"
              />
              <Button
                onClick={handleDriveLinkUpload}
                disabled={!driveLink.trim() || isUploading}
                className="w-full"
              >
                {isUploading ? 'Processing...' : 'Process Drive Link'}
              </Button>
            </CardContent>
          </Card>

          {/* Website URL */}
          <Card>
            <CardHeader>
              <CardTitle className="text-base flex items-center">
                <Globe className="mr-2 h-4 w-4" />
                Website Scraping
              </CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              <Input
                value={websiteUrl}
                onChange={(e) => setWebsiteUrl(e.target.value)}
                placeholder="https://example.com"
                className="w-full"
              />
              <Button
                onClick={handleWebsiteUpload}
                disabled={!websiteUrl.trim() || isUploading}
                className="w-full"
              >
                {isUploading ? 'Scraping...' : 'Scrape Website FAQs'}
              </Button>
            </CardContent>
          </Card>
        </TabsContent>

        <TabsContent value="campaigns" className="space-y-4">
          <CampaignsTab
            onConnect={onCampaignConnect}
            connectedCampaigns={connectedCampaigns}
            onEditCampaignModel={onEditCampaignModel}
            onDisconnectCampaign={onDisconnectCampaign}
            models={models}
          />
        </TabsContent>
      </Tabs>
    </div>
  );
};

export default ModelDetails;
