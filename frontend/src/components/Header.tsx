
import { Bot, Sparkles } from 'lucide-react';

const Header = () => {
  return (
    <header className="bg-white border-b border-slate-200 shadow-sm">
      <div className="px-6 py-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center space-x-3">
            <div className="bg-gradient-to-r from-blue-600 to-purple-600 p-2 rounded-lg">
              <Bot className="h-6 w-6 text-white" />
            </div>
            <div>
              <h1 className="text-xl font-bold text-slate-800">Email Genie AI</h1>
              <p className="text-sm text-slate-600">Intelligent Email Response Assistant</p>
            </div>
          </div>
          <div className="flex items-center space-x-2 text-slate-600">
            <Sparkles className="h-4 w-4" />
            <span className="text-sm font-medium">Powered by Advanced AI Models</span>
          </div>
        </div>
      </div>
    </header>
  );
};

export default Header;
