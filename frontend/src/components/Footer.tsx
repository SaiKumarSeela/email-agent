
const Footer = () => {
  return (
    <footer className="bg-slate-800 text-white py-6">
      <div className="px-6">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-sm text-slate-300">
              © 2025 Email Genie AI. Revolutionizing customer support with AI.
            </p>
          </div>
          <div className="flex space-x-6 text-sm text-slate-400">
            <a href="#" className="hover:text-white transition-colors">Privacy Policy</a>
            <a href="#" className="hover:text-white transition-colors">Terms of Service</a>
            <a href="#" className="hover:text-white transition-colors">Support</a>
          </div>
        </div>
      </div>
    </footer>
  );
};

export default Footer;
