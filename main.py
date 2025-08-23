# main.py - Complete Fixed Version
import tkinter as tk
from tkinter import ttk, scrolledtext, filedialog, messagebox
import threading
import json
import os
from datetime import datetime
import requests
import pandas as pd
from dataclasses import dataclass
from typing import List, Dict, Optional
import ollama
import yfinance as yf
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet


@dataclass
class NewsArticle:
    title: str
    content: str
    source: str
    published_at: str
    url: str
    category: str = ""
    sentiment: str = ""
    impact_score: float = 0.0


@dataclass
class TechnicalData:
    symbol: str
    current_price: float
    volume: int
    rsi: float
    moving_avg_50: float
    moving_avg_200: float
    support_level: float
    resistance_level: float


class FinancialAIAgent:
    def __init__(self):
        self.news_api_key = ""
        self.alpha_vantage_key = ""
        self.fmp_key = ""
        self.ollama_model = "gpt-oss:20b"  
        
    def set_api_keys(self, news_key: str, av_key: str, fmp_key: str):
        """Set API keys for various services"""
        self.news_api_key = news_key
        self.alpha_vantage_key = av_key
        self.fmp_key = fmp_key
    
    def set_ollama_model(self, model_name: str):
        """Set the Ollama model to use"""
        self.ollama_model = model_name
    
    def fetch_news(self, query: str, days: int = 7) -> List[NewsArticle]:
        """Fetch news articles related to the query"""
        articles = []
        
        # News API
        if self.news_api_key:
            try:
                url = f"https://newsapi.org/v2/everything"
                params = {
                    'q': query,
                    'apiKey': self.news_api_key,
                    'language': 'en',
                    'sortBy': 'relevancy',
                    'pageSize': 20
                }
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    for article in data.get('articles', []):
                        articles.append(NewsArticle(
                            title=article.get('title', ''),
                            content=article.get('description', ''),
                            source=article.get('source', {}).get('name', ''),
                            published_at=article.get('publishedAt', ''),
                            url=article.get('url', '')
                        ))
            except Exception as e:
                print(f"Error fetching from News API: {e}")
        
        # Financial Modeling Prep News
        if self.fmp_key and not articles:
            try:
                url = f"https://financialmodelingprep.com/api/v3/stock_news"
                params = {
                    'tickers': query.upper(),
                    'limit': 20,
                    'apikey': self.fmp_key
                }
                response = requests.get(url, params=params, timeout=10)
                if response.status_code == 200:
                    data = response.json()
                    for article in data:
                        articles.append(NewsArticle(
                            title=article.get('title', ''),
                            content=article.get('text', ''),
                            source=article.get('site', ''),
                            published_at=article.get('publishedDate', ''),
                            url=article.get('url', '')
                        ))
            except Exception as e:
                print(f"Error fetching from FMP: {e}")
        
        return articles[:10]  # Limit to 10 most relevant articles
    
    def get_technical_data(self, symbol: str) -> Optional[TechnicalData]:
        """Fetch technical data for a given symbol"""
        try:
            # Use yfinance for basic data
            ticker = yf.Ticker(symbol)
            hist = ticker.history(period="3mo")
            
            if hist.empty:
                return None
            
            current_price = hist['Close'].iloc[-1]
            volume = hist['Volume'].iloc[-1]
            
            # Calculate simple moving averages
            ma_50 = hist['Close'].rolling(window=50).mean().iloc[-1] if len(hist) >= 50 else current_price
            ma_200 = hist['Close'].rolling(window=200).mean().iloc[-1] if len(hist) >= 200 else current_price
            
            # Simple RSI calculation
            delta = hist['Close'].diff()
            gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
            loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
            rs = gain / loss
            rsi = 100 - (100 / (1 + rs)).iloc[-1]
            
            # Simple support/resistance (basic implementation)
            recent_prices = hist['Close'].tail(20)
            support_level = recent_prices.min()
            resistance_level = recent_prices.max()
            
            return TechnicalData(
                symbol=symbol,
                current_price=float(current_price),
                volume=int(volume),
                rsi=float(rsi) if not pd.isna(rsi) else 50.0,
                moving_avg_50=float(ma_50),
                moving_avg_200=float(ma_200),
                support_level=float(support_level),
                resistance_level=float(resistance_level)
            )
        except Exception as e:
            print(f"Error fetching technical data: {e}")
            return None
    
    def analyze_news_with_ai(self, articles: List[NewsArticle]) -> List[NewsArticle]:
        """Analyze news articles using Ollama AI"""
        analyzed_articles = []
        
        for article in articles:
            try:
                prompt = f"""
                Analyze this financial news article and provide:
                1. Category (inflation, interest_rates, gdp, geopolitical, company_specific, earnings, merger, regulation)
                2. Sentiment (bullish, bearish, neutral)
                3. Impact score (0.0 to 1.0, where 1.0 is highest impact)

                Article Title: {article.title}
                Article Content: {article.content}

                Respond in JSON format:
                {{"category": "category_name", "sentiment": "sentiment_value", "impact_score": 0.0}}
                """
                
                response = ollama.generate(model=self.ollama_model, prompt=prompt)
                
                try:
                    # Parse JSON response
                    analysis = json.loads(response['response'])
                    article.category = analysis.get('category', 'general')
                    article.sentiment = analysis.get('sentiment', 'neutral')
                    article.impact_score = analysis.get('impact_score', 0.5)
                except json.JSONDecodeError:
                    # Fallback if JSON parsing fails
                    article.category = 'general'
                    article.sentiment = 'neutral'
                    article.impact_score = 0.5
                
                analyzed_articles.append(article)
                
            except Exception as e:
                print(f"Error analyzing article with AI: {e}")
                # Add article with default values
                article.category = 'general'
                article.sentiment = 'neutral'
                article.impact_score = 0.5
                analyzed_articles.append(article)
        
        return analyzed_articles
    
    def generate_buffett_analysis(self, query: str, articles: List[NewsArticle], 
                                 technical_data: Optional[TechnicalData]) -> str:
        """Generate Warren Buffett-style analysis using Ollama"""
        
        # Prepare context for AI
        news_summary = "\n".join([
            f"- {article.title} (Sentiment: {article.sentiment}, Impact: {article.impact_score})"
            for article in articles[:5]
        ])
        
        tech_summary = ""
        if technical_data:
            tech_summary = f"""
            Technical Data for {technical_data.symbol}:
            - Current Price: ${technical_data.current_price:.2f}
            - RSI: {technical_data.rsi:.2f}
            - 50-day MA: ${technical_data.moving_avg_50:.2f}
            - 200-day MA: ${technical_data.moving_avg_200:.2f}
            - Support: ${technical_data.support_level:.2f}
            - Resistance: ${technical_data.resistance_level:.2f}
            """
        
        prompt = f"""
        You are Warren Buffett analyzing an investment opportunity. Based on the following information about {query}, 
        provide a comprehensive analysis focusing on long-term value creation, intrinsic value, and competitive advantages.

        Recent News Headlines:
        {news_summary}

        {tech_summary}

        Provide your analysis in the following structure:

        EXECUTIVE SUMMARY:
        [One paragraph summarizing key findings and overall outlook]

        KEY NEWS ANALYSIS:
        [Analysis of most impactful news and their implications]

        TECHNICAL & FUNDAMENTAL SYNTHESIS:
        [How technical and fundamental data align or conflict]

        BUFFETT-STYLE PREDICTION:
        [Long-term value assessment focusing on moat, management, and margin of safety]

        ACTIONABLE INSIGHTS:
        [Practical considerations and metrics to monitor]

        Focus on:
        1. Intrinsic value vs market price
        2. Competitive advantages (economic moats)
        3. Management quality indicators
        4. Long-term growth prospects
        5. Margin of safety considerations

        Avoid specific buy/sell recommendations. Instead, provide thoughtful analysis about long-term value.
        """
        
        try:
            response = ollama.generate(model=self.ollama_model, prompt=prompt)
            return response['response']
        except Exception as e:
            return f"Error generating analysis: {e}"


class FinancialAIGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("Financial AI Agent - Warren Buffett Style Analysis")
        self.iconbitmap('finance_icon.ico') if os.path.exists('finance_icon.ico') else None
        self.root.geometry("1200x800")
        
        self.ai_agent = FinancialAIAgent()
        self.current_report = ""
        
        self.setup_gui()
        
    def setup_gui(self):
        """Setup the GUI components"""
        
        # Create notebook for tabs
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill='both', expand=True, padx=10, pady=10)
        
        # Configuration Tab
        config_frame = ttk.Frame(notebook)
        notebook.add(config_frame, text="Configuration")
        
        # Analysis Tab
        analysis_frame = ttk.Frame(notebook)
        notebook.add(analysis_frame, text="Analysis")
        
        self.setup_config_tab(config_frame)
        self.setup_analysis_tab(analysis_frame)
    
    def setup_config_tab(self, parent):
        """Setup configuration tab"""
        
        # API Keys Section
        api_frame = ttk.LabelFrame(parent, text="API Keys", padding=10)
        api_frame.pack(fill='x', padx=10, pady=5)
        
        # News API Key
        ttk.Label(api_frame, text="News API Key:").grid(row=0, column=0, sticky='w', pady=2)
        self.news_api_entry = ttk.Entry(api_frame, width=50, show="*")
        self.news_api_entry.grid(row=0, column=1, padx=5, pady=2)
        
        # Alpha Vantage Key
        ttk.Label(api_frame, text="Alpha Vantage Key:").grid(row=1, column=0, sticky='w', pady=2)
        self.av_api_entry = ttk.Entry(api_frame, width=50, show="*")
        self.av_api_entry.grid(row=1, column=1, padx=5, pady=2)
        
        # Financial Modeling Prep Key
        ttk.Label(api_frame, text="FMP API Key:").grid(row=2, column=0, sticky='w', pady=2)
        self.fmp_api_entry = ttk.Entry(api_frame, width=50, show="*")
        self.fmp_api_entry.grid(row=2, column=1, padx=5, pady=2)
        
        # Model Configuration Section
        model_frame = ttk.LabelFrame(parent, text="AI Model Configuration", padding=10)
        model_frame.pack(fill='x', padx=10, pady=5)

        # Model Selection Dropdown
        ttk.Label(model_frame, text="Select Ollama Model:").grid(row=0, column=0, sticky='w', pady=2)
    
        # Define your two models with detailed descriptions
        self.available_models = {
            "gpt-oss:20b": "GPT-OSS 20B (OpenAI - Best for deep financial analysis & reasoning)",
            "llama3:8b": "Llama3 8B (Meta - Faster responses, good general analysis)"
        }
        
        # Create dropdown
        self.model_var = tk.StringVar(value="gpt-oss:20b")  # Default to GPT-OSS
        self.model_dropdown = ttk.Combobox(
            model_frame, 
            textvariable=self.model_var,
            values=list(self.available_models.keys()),
            state="readonly",
            width=35
        )
        self.model_dropdown.grid(row=0, column=1, padx=5, pady=2)
    
        # Model description with performance info
        self.model_desc_var = tk.StringVar(value=self.available_models["gpt-oss:20b"])
        self.model_desc_label = ttk.Label(
            model_frame, 
            textvariable=self.model_desc_var,
            foreground="blue",
            font=("Arial", 8, "italic")
        )
        self.model_desc_label.grid(row=1, column=1, sticky='w', padx=5)
    
        # Performance indicator
        self.model_perf_var = tk.StringVar()
        self.model_perf_label = ttk.Label(
            model_frame,
            textvariable=self.model_perf_var,
            foreground="gray",
            font=("Arial", 7)
        )
        self.model_perf_label.grid(row=2, column=1, sticky='w', padx=5)
    
        # Update performance info on selection
        self.model_dropdown.bind('<<ComboboxSelected>>', self.on_model_selection_change)
        self.update_model_performance_info("gpt-oss:20b")  # Set initial info
        
        # Model management buttons
        button_frame = ttk.Frame(model_frame)
        button_frame.grid(row=3, column=1, sticky='w', padx=5, pady=5)
        
        ttk.Button(button_frame, text="Test Connection", 
                command=self.test_ollama_connection).pack(side='left', padx=(0, 5))
        
        ttk.Button(button_frame, text="Check Installed Models", 
                command=self.check_installed_models).pack(side='left', padx=5)
        
        ttk.Button(button_frame, text="Install Selected Model", 
                command=self.install_selected_model).pack(side='left', padx=5)
        
        # Model status indicator
        self.model_status_var = tk.StringVar(value="")
        self.model_status_label = ttk.Label(
            model_frame, 
            textvariable=self.model_status_var,
            foreground="green"
        )
        self.model_status_label.grid(row=4, column=1, sticky='w', padx=5)
        
        # Save Configuration Button
        ttk.Button(api_frame, text="Save Configuration", 
                command=self.save_configuration).grid(row=3, column=1, pady=10)

        # Instructions
        instructions = """
Model Selection Guide:

🤖 GPT-OSS:20B (Recommended for Deep Analysis)
• Best for: Comprehensive Warren Buffett-style analysis
• Strengths: Superior reasoning, intrinsic value analysis
• Speed: 2-4 tokens/second
• RAM Usage: 12-14GB
• Use when: You want the highest quality financial insights

🦙 Llama3:8B (Recommended for Quick Analysis)  
• Best for: Fast sector analysis, general market insights
• Strengths: Balanced performance, good general knowledge
• Speed: 4-8 tokens/second  
• RAM Usage: 8-10GB
• Use when: You need faster responses for multiple queries

Setup Steps:
1. Get free API keys (News API, Alpha Vantage, FMP)
2. Install Ollama: https://ollama.ai/
3. Select your preferred model from dropdown
4. Click "Check Installed Models" to verify
5. Install missing models if needed
6. Test connection and save configuration

Your System: i7-13650HX, 16GB RAM
✅ Perfect for both models
✅ Can switch between them anytime
✅ Expect excellent performance with either choice

Switching Strategy:
• Start analysis with GPT-OSS:20B for detailed reports
• Switch to Llama3:8B for quick follow-up questions
• Both models will give you professional financial analysis
        """
        
        inst_frame = ttk.LabelFrame(parent, text="Setup Instructions", padding=10)
        inst_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        inst_text = tk.Text(inst_frame, wrap='word', height=10)
        inst_text.insert('1.0', instructions)
        inst_text.config(state='disabled')
        inst_text.pack(fill='both', expand=True)

    # MISSING METHODS - ADD THESE:
    
    def update_model_performance_info(self, model_name):
        """Update performance information for selected model"""
        performance_info = {
            "gpt-oss:20b": "RAM: ~12-14GB | Speed: 2-4 tokens/sec | Quality: Excellent",
            "llama3:8b": "RAM: ~8-10GB | Speed: 4-8 tokens/sec | Quality: Very Good"
        }
        
        self.model_perf_var.set(performance_info.get(model_name, ""))

    def on_model_selection_change(self, event):
        """Handle model selection change with performance updates"""
        selected_model = self.model_var.get()
        if selected_model in self.available_models:
            self.model_desc_var.set(self.available_models[selected_model])
            self.update_model_performance_info(selected_model)
            self.model_status_var.set("")  # Clear previous status
            
            # Update AI agent model
            self.ai_agent.set_ollama_model(selected_model)
            
            # Show quick tip based on selection
            tips = {
                "gpt-oss:20b": "💡 Best for: Complex analysis, intrinsic value calculations, detailed reports",
                "llama3:8b": "💡 Best for: Quick insights, sector analysis, general market commentary"
            }
            
            # Show tip temporarily
            tip = tips.get(selected_model, "")
            if tip:
                self.model_status_var.set(tip)
                # Clear tip after 3 seconds
                self.root.after(3000, lambda: self.model_status_var.set(""))

    def check_installed_models(self):
        """Check which of your two models are installed"""
        try:
            import subprocess
            result = subprocess.run(['ollama', 'list'], capture_output=True, text=True)
            
            if result.returncode == 0:
                installed_models = result.stdout.lower()
                status_text = "Your Models Status:\n\n"
                
                model_checks = {
                    "gpt-oss:20b": "gpt-oss",
                    "llama3:8b": "llama3"
                }
                
                for full_model, check_name in model_checks.items():
                    if check_name in installed_models:
                        status_text += f"✅ {full_model} - Installed & Ready\n"
                    else:
                        status_text += f"❌ {full_model} - Not Installed\n"
                
                status_text += f"\nCurrent Selection: {self.model_var.get()}"
                messagebox.showinfo("Model Status", status_text)
            else:
                messagebox.showerror("Error", "Failed to check Ollama. Make sure it's running.")
                
        except FileNotFoundError:
            messagebox.showerror("Error", "Ollama not found. Please install Ollama first.")
        except Exception as e:
            messagebox.showerror("Error", f"Error checking models: {str(e)}")

    def install_selected_model(self):
        """Install the currently selected model with specific info"""
        selected_model = self.model_var.get()
        
        # Model-specific installation info
        install_info = {
            "gpt-oss:20b": "Download size: ~12GB | Requires: 16GB RAM | Time: 10-30 minutes",
            "llama3:8b": "Download size: ~4.7GB | Requires: 8GB RAM | Time: 5-15 minutes"
        }
        
        info = install_info.get(selected_model, "Large download required")
        
        # Confirm installation with specific details
        response = messagebox.askyesno(
            "Install Model", 
            f"Install {selected_model}?\n\n{info}\n\nProceed with installation?"
        )
        
        if not response:
            return
        
        # Show progress dialog
        progress_window = tk.Toplevel(self.root)
        progress_window.title(f"Installing {selected_model}")
        progress_window.geometry("500x180")
        progress_window.transient(self.root)
        progress_window.grab_set()
        
        ttk.Label(progress_window, text=f"Installing {selected_model}...", 
                  font=("Arial", 10, "bold")).pack(pady=10)
        
        progress_bar = ttk.Progressbar(progress_window, mode='indeterminate')
        progress_bar.pack(pady=10, padx=20, fill='x')
        progress_bar.start()
        
        status_label = ttk.Label(progress_window, text="Initializing download...")
        status_label.pack(pady=5)
        
        # Estimated time label
        time_estimates = {
            "gpt-oss:20b": "Estimated time: 10-30 minutes",
            "llama3:8b": "Estimated time: 5-15 minutes"
        }
        time_label = ttk.Label(progress_window, text=time_estimates.get(selected_model, ""),
                              foreground="gray")
        time_label.pack(pady=2)
        
        def install_model():
            try:
                import subprocess
                process = subprocess.Popen(
                    ['ollama', 'pull', selected_model], 
                    stdout=subprocess.PIPE, 
                    stderr=subprocess.STDOUT,
                    text=True
                )
                
                while True:
                    output = process.stdout.readline()
                    if output == '' and process.poll() is not None:
                        break
                    if output:
                        clean_output = output.strip()
                        if clean_output:
                            # Update status (limit to 60 chars for display)
                            display_text = clean_output[:60] + "..." if len(clean_output) > 60 else clean_output
                            self.root.after(0, lambda text=display_text: status_label.config(text=text))
                
                return_code = process.poll()
                
                # Close progress window and show result
                self.root.after(0, progress_window.destroy)
                
                if return_code == 0:
                    success_msg = f"{selected_model} installed successfully!\n\nYou can now use this model for financial analysis."
                    self.root.after(0, lambda: messagebox.showinfo("Success", success_msg))
                    self.root.after(0, lambda: self.model_status_var.set("✅ Model Ready for Analysis"))
                else:
                    self.root.after(0, lambda: messagebox.showerror("Error", f"Failed to install {selected_model}"))
                    
            except Exception as e:
                self.root.after(0, progress_window.destroy)
                self.root.after(0, lambda: messagebox.showerror("Error", f"Installation error: {str(e)}"))
        
        # Run installation in separate thread
        import threading
        install_thread = threading.Thread(target=install_model)
        install_thread.daemon = True
        install_thread.start()
    
    def setup_analysis_tab(self, parent):
        """Setup analysis tab"""
        
        # Query Input Section
        query_frame = ttk.LabelFrame(parent, text="Analysis Query", padding=10)
        query_frame.pack(fill='x', padx=10, pady=5)
        
        ttk.Label(query_frame, text="Enter symbol, company, or sector to analyze:").pack(anchor='w')
        
        input_frame = ttk.Frame(query_frame)
        input_frame.pack(fill='x', pady=5)
        
        self.query_entry = ttk.Entry(input_frame, width=30)
        self.query_entry.pack(side='left', padx=(0, 5))
        
        self.analyze_button = ttk.Button(input_frame, text="Analyze", 
                                       command=self.run_analysis)
        self.analyze_button.pack(side='left', padx=5)
        
        self.download_button = ttk.Button(input_frame, text="Download Report", 
                                        command=self.download_report, state='disabled')
        self.download_button.pack(side='left', padx=5)
        
        # Progress Bar
        self.progress = ttk.Progressbar(query_frame, mode='indeterminate')
        self.progress.pack(fill='x', pady=5)
        
        # Results Section
        results_frame = ttk.LabelFrame(parent, text="Analysis Results", padding=10)
        results_frame.pack(fill='both', expand=True, padx=10, pady=5)
        
        self.results_text = scrolledtext.ScrolledText(results_frame, wrap='word')
        self.results_text.pack(fill='both', expand=True)
    
    def test_ollama_connection(self):
        """Test connection to currently selected Ollama model"""
        try:
            selected_model = self.model_var.get()
            response = ollama.generate(model=selected_model, prompt="Hello, respond with 'Connection successful'")
            
            self.model_status_var.set("✅ Connection Successful")
            messagebox.showinfo("Success", f"Ollama connection successful!\nModel: {selected_model}")
            
        except Exception as e:
            self.model_status_var.set("❌ Connection Failed")
            error_msg = str(e)
            
            if "not found" in error_msg:
                messagebox.showerror("Error", 
                    f"Model {selected_model} not found.\n\nClick 'Install Selected Model' to download it.")
            else:
                messagebox.showerror("Error", f"Failed to connect to Ollama:\n{error_msg}")
    
    def save_configuration(self):
        """Save API configuration including selected model"""
        news_key = self.news_api_entry.get()
        av_key = self.av_api_entry.get()
        fmp_key = self.fmp_api_entry.get()
        model = self.model_var.get()  # Changed from entry to dropdown
        
        self.ai_agent.set_api_keys(news_key, av_key, fmp_key)
        self.ai_agent.set_ollama_model(model)
        
        # Save to config file
        config = {
            'news_api_key': news_key,
            'alpha_vantage_key': av_key,
            'fmp_key': fmp_key,
            'ollama_model': model
        }
        
        try:
            with open('config.json', 'w') as f:
                json.dump(config, f)
            messagebox.showinfo("Success", "Configuration saved successfully!")
            self.model_status_var.set("✅ Configuration Saved")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to save configuration: {e}")
    
    def run_analysis(self):
        """Run the financial analysis"""
        query = self.query_entry.get().strip()
        if not query:
            messagebox.showwarning("Warning", "Please enter a query to analyze")
            return
        
        self.analyze_button.config(state='disabled')
        self.progress.start()
        self.results_text.delete('1.0', 'end')
        self.results_text.insert('1.0', "Starting analysis...\n")
        
        # Run analysis in separate thread
        thread = threading.Thread(target=self._perform_analysis, args=(query,))
        thread.daemon = True
        thread.start()
    
    def _perform_analysis(self, query):
        """Perform the actual analysis (runs in separate thread)"""
        try:
            self._update_results("🔍 Fetching news articles...\n")
            articles = self.ai_agent.fetch_news(query)
            
            self._update_results(f"📰 Found {len(articles)} articles\n")
            self._update_results("🤖 Analyzing news with AI...\n")
            analyzed_articles = self.ai_agent.analyze_news_with_ai(articles)
            
            self._update_results("📊 Fetching technical data...\n")
            technical_data = self.ai_agent.get_technical_data(query)
            
            self._update_results("🧠 Generating Warren Buffett-style analysis...\n")
            analysis = self.ai_agent.generate_buffett_analysis(query, analyzed_articles, technical_data)
            
            self.current_report = f"""
FINANCIAL ANALYSIS REPORT
Generated on: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
Query: {query}
Model Used: {self.ai_agent.ollama_model}

{analysis}

---
SUPPORTING DATA:

News Articles Analyzed:
"""
            
            for i, article in enumerate(analyzed_articles[:5], 1):
                self.current_report += f"""
{i}. {article.title}
   Source: {article.source}
   Sentiment: {article.sentiment}
   Impact Score: {article.impact_score}
   Category: {article.category}
"""
            
            if technical_data:
                self.current_report += f"""
Technical Data Summary:
- Symbol: {technical_data.symbol}
- Current Price: ${technical_data.current_price:.2f}
- RSI: {technical_data.rsi:.2f}
- 50-day Moving Average: ${technical_data.moving_avg_50:.2f}
- 200-day Moving Average: ${technical_data.moving_avg_200:.2f}
- Support Level: ${technical_data.support_level:.2f}
- Resistance Level: ${technical_data.resistance_level:.2f}
"""
            
            # Update GUI in main thread
            self.root.after(0, self._analysis_complete)
            
        except Exception as e:
            error_msg = f"Error during analysis: {str(e)}"
            self.root.after(0, lambda: self._update_results(error_msg))
            self.root.after(0, self._analysis_complete)
    
    def _update_results(self, text):
        """Update results text (thread-safe)"""
        self.results_text.insert('end', text)
        self.results_text.see('end')
        self.root.update_idletasks()
    
    def _analysis_complete(self):
        """Called when analysis is complete"""
        self.progress.stop()
        self.analyze_button.config(state='normal')
        self.download_button.config(state='normal')
        self.results_text.delete('1.0', 'end')
        self.results_text.insert('1.0', self.current_report)
    
    def download_report(self):
        """Download the report as a text file"""
        if not self.current_report:
            messagebox.showwarning("Warning", "No report to download")
            return
        
        filename = filedialog.asksaveasfilename(
            defaultextension=".txt",
            filetypes=[("Text files", "*.txt"), ("All files", "*.*")]
        )
        
        if filename:
            try:
                with open(filename, 'w', encoding='utf-8') as f:
                    f.write(self.current_report)
                messagebox.showinfo("Success", f"Report saved to {filename}")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to save report: {e}")
    
    def load_configuration(self):
        """Load configuration from file including model selection"""
        try:
            with open('config.json', 'r') as f:
                config = json.load(f)
            
            self.news_api_entry.insert(0, config.get('news_api_key', ''))
            self.av_api_entry.insert(0, config.get('alpha_vantage_key', ''))
            self.fmp_api_entry.insert(0, config.get('fmp_key', ''))
            
            # Set model dropdown
            saved_model = config.get('ollama_model', 'gpt-oss:20b')
            if saved_model in self.available_models:
                self.model_var.set(saved_model)
                self.model_desc_var.set(self.available_models[saved_model])
            
        except FileNotFoundError:
            pass  # Config file doesn't exist yet
        except Exception as e:
            print(f"Error loading configuration: {e}")


def main():
    root = tk.Tk()
    app = FinancialAIGUI(root)
    app.load_configuration()
    root.mainloop()


if __name__ == "__main__":
    main()
