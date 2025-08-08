
import { Check } from 'lucide-react';

interface Model {
  id: string;
  name: string;
  description: string;
  parameters: string;
  tensorType: string;
  size: string;
  performance: string;
}

interface ModelSelectorProps {
  models: Model[];
  selectedModel: Model;
  onModelSelect: (model: Model) => void;
}

const ModelSelector = ({ models, selectedModel, onModelSelect }: ModelSelectorProps) => {
  return (
    <div className="p-4">
      <h2 className="text-lg font-semibold text-slate-800 mb-4">AI Models</h2>
      <div className="space-y-2">
        {models.map((model) => (
          <button
            key={model.id}
            onClick={() => onModelSelect(model)}
            className={`w-full text-left p-3 rounded-lg transition-all duration-200 ${
              selectedModel.id === model.id
                ? 'bg-gradient-to-r from-blue-500 to-purple-500 text-white shadow-md'
                : 'bg-slate-50 hover:bg-slate-100 text-slate-700'
            }`}
          >
            <div className="flex items-center justify-between">
              <div className="flex-1">
                <h3 className="font-medium text-sm leading-tight">{model.name}</h3>
                <p className={`text-xs mt-1 ${
                  selectedModel.id === model.id ? 'text-blue-100' : 'text-slate-500'
                }`}>
                  {model.parameters || 'N/A'} parameters
                </p>
              </div>
              {selectedModel.id === model.id && (
                <Check className="h-4 w-4 text-white flex-shrink-0 ml-2" />
              )}
            </div>
          </button>
        ))}
      </div>
    </div>
  );
};

export default ModelSelector;
