# """
# Clinical Trial SQL Chatbot with Intelligent Visualization using LangGraph
# Updated for LangChain v1.0
# """

# import os
# import sqlite3
# import streamlit as st
# import pandas as pd
# import plotly.graph_objects as go
# import plotly.express as px
# from typing import Dict, Any, List, Optional, TypedDict
# from dotenv import load_dotenv
# import json
# import re

# # LangChain imports - Updated for v1
# from langchain_openai import ChatOpenAI
# from langchain_community.utilities import SQLDatabase
# from langchain_community.agent_toolkits import SQLDatabaseToolkit
# from langchain_core.messages import HumanMessage, AIMessage, SystemMessage
# from langchain_core.prompts import PromptTemplate
# from langchain.agents import create_agent
# from langgraph.graph import StateGraph, END
# from langgraph.checkpoint.memory import InMemorySaver

# # Load environment variables
# load_dotenv()

# # Streamlit configuration
# st.set_page_config(
#     page_title="Clinical Trial AI Assistant",
#     page_icon="🔬",
#     layout="wide",
#     initial_sidebar_state="collapsed"
# )

# # Custom CSS for clean UI
# st.markdown("""
# <style>
#     .main-header {
#         font-size: 2.5rem;
#         color: #1f77b4;
#         text-align: center;
#         margin-bottom: 2rem;
#         font-weight: 600;
#     }
#     .subtitle {
#         text-align: center;
#         color: #666;
#         margin-bottom: 2rem;
#         font-size: 1.1rem;
#     }
#     .css-1d391kg {
#         display: none;
#     }
#     .stChatMessage {
#         border-radius: 10px;
#         margin-bottom: 1rem;
#     }
#     .stChatInput > div {
#         border-radius: 25px;
#     }
#     .visualization-container {
#         border: 1px solid #ddd;
#         border-radius: 10px;
#         padding: 1rem;
#         margin: 1rem 0;
#         background-color: #fafafa;
#     }
#     .chat-message {
#         padding: 1.5rem;
#         border-radius: 10px;
#         margin-bottom: 1rem;
#     }
#     .user-message {
#         background-color: #e6f3ff;
#         margin-left: 20%;
#     }
#     .assistant-message {
#         background-color: #f0f2f6;
#         margin-right: 20%;
#     }
#     .metric-card {
#         background-color: white;
#         padding: 1rem;
#         border-radius: 8px;
#         box-shadow: 0 2px 4px rgba(0,0,0,0.1);
#         text-align: center;
#     }
#     .stProgress > div > div > div > div {
#         background-color: #1f77b4;
#     }
# </style>
# """, unsafe_allow_html=True)

# # State definition for LangGraph
# class GraphState(TypedDict):
#     user_question: str
#     sql_response: str
#     visualization_intent: str
#     dataframe_json: Optional[str]
#     visualization_config: Optional[Dict[str, Any]]
#     final_response: str
#     error: Optional[str]

# class VisualizationEngine:
#     """Handles creation of clinical trial visualizations using Code 2 design pattern."""
    
#     def __init__(self):
#         # Updated for LangChain v1 - use model instances
#         self.llm = ChatOpenAI(model="gpt-4o", temperature=0)
#         self.llm_small = ChatOpenAI(model="gpt-4o-mini", temperature=0)

#     def create_dataframe_from_response(self, user_question: str, sql_response: str) -> Optional[str]:
#         """Create DataFrame JSON from SQL response for visualization with proper NR handling."""
#         df_prompt = PromptTemplate.from_template("""
#         Extract the key data from this clinical trial response and create a structured DataFrame.
        
#         USER QUESTION: {user_question}
        
#         SQL RESPONSE: {sql_response}
        
#         Create a JSON representation of a pandas DataFrame with the following requirements:
#         1. Extract regimen names and their corresponding metrics
#         2. Include only numerical metrics that can be visualized (ORR, CR, PR, DCR, PFS, OS, etc.)
#         3. Clean percentage values (remove % sign, convert to float)
#         4. For survival endpoints (PFS, OS, DoR), preserve "NR" or "Not reached" values EXACTLY as "NR" - do NOT convert to null
#         5. Handle other missing values as null
#         6. Structure should be: {{"Regimen": [...], "Metric1": [...], "Metric2": [...]}}
#         7. Do not round off or change metric values.
                                                 
#         CRITICAL: For survival metrics (mPFS, mOS, mDoR), if you see "NR", "Not reached", "NE", or "Not estimable", 
#         preserve these EXACTLY as they appear in the output JSON. Do not convert them to null or empty strings.
        
#         Example output format:
#         {{
#             "Regimen": ["Regimen A", "Regimen B", "Regimen C"],
#             "ORR": [45.0, 58.3, 47.2],
#             "CR": [18.7, 22.0, 22.2],
#             "PR": [26.3, 36.3, 25.0],
#             "mPFS": [11.5, "NR", "NE"],
#             "mOS": ["NR", "NR", 15.8]
#         }}
        
#         Only return the JSON object, no explanations.
#         """)
        
#         try:
#             response = self.llm.invoke(df_prompt.format(
#                 user_question=user_question,
#                 sql_response=sql_response
#             ))
            
#             content = response.content.strip()
#             json_match = re.search(r'\{.*\}', content, re.DOTALL)
            
#             if json_match:
#                 json_str = json_match.group(0)
                
#                 try:
#                     test_data = json.loads(json_str)
#                     print(f"JSON validation successful. Keys: {list(test_data.keys())}")
                    
#                     for key, values in test_data.items():
#                         nr_count = sum(1 for v in values if str(v).upper() == 'NR')
#                         if nr_count > 0:
#                             print(f"Found {nr_count} NR values in column '{key}': {values}")
                    
#                     return json_str
#                 except json.JSONDecodeError as e:
#                     st.error(f"Generated invalid JSON: {e}")
#                     return None
#             else:
#                 st.error(f"Could not extract JSON from response: {content}")
#                 return None
                
#         except Exception as e:
#             st.error(f"Error creating dataframe: {e}")
#             return None
    
#     def detect_visualization_intent(self, user_question: str, sql_response: str) -> str:
#         """Detect if user wants visualization based on question and response."""
        
#         comparison_keywords = ['compare', 'comparison', 'versus', 'vs', 'between', 'across', 'different']
        
#         question_lower = user_question.lower()
#         response_lower = sql_response.lower()
        
#         has_comparison = any(keyword in question_lower for keyword in comparison_keywords)
#         percentage_count = response_lower.count('%')
#         numeric_pattern_count = len(re.findall(r'\d+\.?\d*%?', sql_response))
        
#         if has_comparison and percentage_count > 1:
#             return "yes"
#         elif numeric_pattern_count > 3:
#             return "yes"
        
#         intent_prompt = PromptTemplate.from_template("""
#         Analyze the user question and SQL response to determine if visualization would be helpful.
        
#         USER QUESTION: {user_question}
        
#         SQL RESPONSE: {sql_response}
        
#         Return "yes" if:
#         - User asks for comparison between regimens/trials
#         - Response contains multiple numerical values that can be compared
#         - Question involves efficacy metrics (ORR, PFS, OS, etc.) for multiple regimens
#         - Question asks about trends, rankings, or comparisons
#         - Response has tabular data that would benefit from charts
        
#         Return "no" if:
#         - Question is about single value lookup
#         - Response is purely textual explanation
#         - No comparative numerical data present
#         - User asks for definitions or explanations
        
#         Respond with ONLY "yes" or "no", nothing else.
#         """)
        
#         try:
#             response = self.llm_small.invoke(intent_prompt.format(
#                 user_question=user_question,
#                 sql_response=sql_response
#             ))
#             result = response.content.strip().lower()
#             return "yes" if "yes" in result else "no"
#         except Exception as e:
#             st.error(f"Error detecting visualization intent: {e}")
#             return "no"
    
#     def check_visualization_necessity(self, query: str, response: str) -> bool:
#         """Enhanced logic to determine if visualization is needed."""
#         query_lower = query.lower()
#         response_lower = response.lower()
        
#         comparison_indicators = [
#             'compare', 'comparison', 'versus', 'vs', 'vs.', 'against',
#             'difference', 'better', 'best', 'worse', 'worst', 'superior', 'inferior',
#             'efficacy', 'effectiveness', 'performance', 'which', 'what is the'
#         ]
        
#         has_comparison_intent = any(indicator in query_lower for indicator in comparison_indicators)
        
#         trial_indicators = ['trial', 'regimen', 'study', 'phase', 'arm']
#         multiple_treatments = sum(1 for indicator in trial_indicators if response_lower.count(indicator) > 1) >= 2
        
#         has_structured_data = (
#             '|' in response and response.count('|') > 10 or
#             response_lower.count('orr') > 1 or
#             response_lower.count('pfs') > 1 or
#             response_lower.count('%') >= 3
#         )
        
#         numerical_patterns = [
#             r'\d+\.?\d*%',
#             r'\d+\.?\d*\s*months?',
#             r'\d+\.?\d*\s*mos',
#             r'hr[:\s]*\d+\.?\d*',
#             r'p[:\s]*[<>=]\s*\d+'
#         ]
        
#         numerical_metrics = 0
#         for pattern in numerical_patterns:
#             numerical_metrics += len(re.findall(pattern, response_lower))
        
#         has_sufficient_metrics = numerical_metrics >= 3
        
#         should_visualize = (
#             (has_comparison_intent and (multiple_treatments or has_structured_data)) or
#             (has_structured_data and has_sufficient_metrics) or
#             (multiple_treatments and has_sufficient_metrics)
#         )
        
#         return should_visualize
    
#     def get_trial_arms_for_visualization(self, df_json: str) -> pd.DataFrame:
#         """Convert JSON dataframe for visualization."""
#         try:
#             if not df_json or df_json.strip() == "":
#                 return pd.DataFrame()
                
#             data = json.loads(df_json)
#             df = pd.DataFrame(data)
            
#             if df.empty:
#                 return pd.DataFrame()
            
#             treatment_col = df.columns[0] if len(df.columns) > 0 else 'Regimen'
            
#             if treatment_col in df.columns:
#                 df['Display_Name'] = df[treatment_col].apply(lambda x: str(x)[:70])
#             else:
#                 df['Display_Name'] = df.iloc[:, 0].apply(lambda x: str(x)[:70])
            
#             return df
            
#         except json.JSONDecodeError as e:
#             st.error(f"JSON decode error: {e}")
#             return pd.DataFrame()
#         except Exception as e:
#             st.error(f"Error processing visualization data: {e}")
#             return pd.DataFrame()
    
#     def identify_relevant_metrics_from_context(self, query: str, response: str, df: pd.DataFrame) -> List[str]:
#         """Enhanced metric identification to include all available clinical metrics."""
#         potential_metrics = []
        
#         # Updated metric patterns for new schema
#         clinical_metric_patterns = [
#             'overall_response_rate_percent', 'complete_response_percent', 'partial_response_percent',
#             'disease_control_rate_percent', 'median_pfs_months', 'median_os_months',
#             'median_duration_of_response_months',
#             'pfs_rate_1_year_percent', 'pfs_rate_2_year_percent', 'pfs_rate_3_year_percent',
#             'pfs_rate_4_year_percent', 'pfs_rate_5_year_percent',
#             'os_rate_1_year_percent', 'os_rate_2_year_percent', 'os_rate_3_year_percent',
#             'os_rate_4_year_percent', 'os_rate_5_year_percent',
#             'grade_3_4_treatment_related_aes', 'grade_3_or_higher_treatment_related_aes',
#             'grade_3_or_higher_treatment_emergent_aes', 'grade_3_4_treatment_emergent_aes',
#             'grade_3_or_higher_immune_related_aes', 'grade_3_4_immune_related_aes',
#             'treatment_related_deaths', 'all_grade_5_adverse_events',
#             'ORR', 'CR', 'PR', 'DCR', 'mPFS', 'mOS', 'mDoR'
#         ]
        
#         for col in df.columns:
#             col_lower = col.lower()
            
#             skip_patterns = ['id', 'name', 'url', 'note', 'comment', 'source', 'tag', 
#                            'display_name', 'regimen', 'trial', 'acronym', 'developer', 
#                            'phase', 'biomarker', 'histology', 'indication', 'details']
            
#             if any(skip in col_lower for skip in skip_patterns):
#                 continue
            
#             if col in clinical_metric_patterns:
#                 potential_metrics.append(col)
#                 continue
            
#             metric_keywords = [
#                 'orr', 'cr', 'pr', 'dcr', 'pfs', 'os', 'dor', 'rate', 'hr', 'survival',
#                 'response', 'trae', 'teae', 'aes', 'death', 'follow', 'median',
#                 'grade', 'gr', 'adverse', 'toxic', 'safety', 'percent'
#             ]
            
#             if any(keyword in col_lower for keyword in metric_keywords):
#                 non_empty_count = df[col].dropna().astype(str).str.strip()
#                 non_empty_count = non_empty_count[non_empty_count != ''].shape[0]
                
#                 if non_empty_count > 0:
#                     potential_metrics.append(col)
        
#         if not potential_metrics:
#             return []
        
#         response_metrics = []
#         response_lower = response.lower()
        
#         for metric in potential_metrics:
#             metric_lower = metric.lower().replace('_', ' ')
            
#             if metric_lower in response_lower or metric.lower() in response_lower:
#                 response_metrics.append(metric)
        
#         if response_metrics:
#             final_metrics = response_metrics[:8]
#         else:
#             priority_order = [
#                 'ORR', 'overall_response_rate_percent',
#                 'mPFS', 'median_pfs_months',
#                 'mOS', 'median_os_months',
#                 'CR', 'complete_response_percent',
#                 'PR', 'partial_response_percent',
#                 'DCR', 'disease_control_rate_percent',
#                 'grade_3_4_treatment_related_aes',
#                 'grade_3_or_higher_treatment_related_aes',
#                 'pfs_rate_1_year_percent', 'pfs_rate_2_year_percent',
#                 'os_rate_1_year_percent', 'os_rate_2_year_percent',
#                 'mDoR', 'median_duration_of_response_months'
#             ]
            
#             final_metrics = []
#             for priority_metric in priority_order:
#                 if priority_metric in potential_metrics:
#                     final_metrics.append(priority_metric)
#                 if len(final_metrics) >= 6:
#                     break
            
#             if len(final_metrics) < 4:
#                 remaining = [m for m in potential_metrics if m not in final_metrics][:4-len(final_metrics)]
#                 final_metrics.extend(remaining)
        
#         print(f"Available columns in df: {list(df.columns)}")
#         print(f"Identified potential metrics: {potential_metrics}")
#         print(f"Final selected metrics: {final_metrics}")
        
#         return final_metrics
    
#     def display_bar_charts(self, df: pd.DataFrame, trial_col: str, metric_cols: List[str], key_prefix: str = ""):
#         """Display bar charts with constant bar thickness regardless of number of treatments."""
#         if df.empty:
#             st.info("No data available for visualization")
#             return
        
#         if 'Display_Name' not in df.columns:
#             df['Display_Name'] = df[trial_col].apply(lambda x: str(x)[:70])
        
#         df_viz = df.copy()
        
#         available_metrics = [col for col in metric_cols if col in df_viz.columns]
#         if not available_metrics:
#             st.info("No metrics available for visualization")
#             return
        
#         months_metrics = [
#             'median_pfs_months', 'median_os_months', 'median_duration_of_response_months',
#             'median_follow_up', 'mpfs', 'mos', 'mdor', 'mfu'
#         ]
        
#         percentage_metrics = [
#             'overall_response_rate_percent', 'complete_response_percent', 'partial_response_percent',
#             'disease_control_rate_percent', 'pfs_rate', 'os_rate', 'orr', 'cr', 'pr', 'dcr',
#             'grade', 'aes', 'adverse'
#         ]
        
#         melted = pd.melt(df_viz[['Display_Name'] + available_metrics], 
#                         id_vars='Display_Name',
#                         var_name="Metric", 
#                         value_name="RawValue")
        
#         melted["RawValue"] = melted["RawValue"].astype(str).str.strip()
        
#         missing_values = {"", "na", "n/a", "nan", "none", "null", "not available"}
#         not_reached_values = {"nr", "not reached", "not_reached", "notreached", "not-reached"}
#         not_estimable_values = {"ne", "not estimable", "not_estimable", "notestimable", "not-estimable"}
        
#         melted["RawValue_lower"] = melted["RawValue"].str.lower().str.strip()
#         melted["IsMissing"] = melted["RawValue_lower"].isin(missing_values)
#         melted["IsNotReached"] = melted["RawValue_lower"].isin(not_reached_values)
#         melted["IsNotEstimable"] = melted["RawValue_lower"].isin(not_estimable_values)
        
#         melted["Value"] = melted["RawValue"].str.replace('%', '', regex=False)
#         melted["Value"] = melted["Value"].str.replace('months', '', regex=False)
#         melted["Value"] = melted["Value"].str.replace('mos', '', regex=False)
#         melted["Value"] = melted["Value"].str.extract(r'([\d.]+)', expand=False)
#         melted["Value"] = pd.to_numeric(melted["Value"], errors='coerce')
        
#         def get_metric_type(metric_name):
#             metric_lower = metric_name.lower().strip()
#             if any(month_metric in metric_lower for month_metric in months_metrics):
#                 return 'months'
#             elif any(pct_metric in metric_lower for pct_metric in percentage_metrics):
#                 return 'percentage'
#             else:
#                 return 'other'
        
#         melted["MetricType"] = melted["Metric"].apply(get_metric_type)
        
#         months_data = melted[(melted["MetricType"] == "months") & (~melted["Value"].isna())]
#         percentage_data = melted[(melted["MetricType"] == "percentage") & (~melted["Value"].isna())]
#         other_data = melted[(melted["MetricType"] == "other") & (~melted["Value"].isna())]
        
#         months_max = months_data["Value"].max() if not months_data.empty else 100
#         months_scale_max = months_max * 1.1
        
#         percentage_max = percentage_data["Value"].max() if not percentage_data.empty else 100
#         percentage_scale_max = min(percentage_max * 1.1, 100)
        
#         other_max = other_data["Value"].max() if not other_data.empty else 100
#         other_scale_max = other_max * 1.1
        
#         def calculate_normalized_plot_value(row):
#             if row["IsMissing"] or row["IsNotReached"] or row["IsNotEstimable"]:
#                 return 2
#             elif pd.isna(row["Value"]):
#                 return 0
#             else:
#                 if row["MetricType"] == "months":
#                     return (row["Value"] / months_scale_max) * 100 if months_scale_max > 0 else 0
#                 elif row["MetricType"] == "percentage":
#                     return (row["Value"] / percentage_scale_max) * 100 if percentage_scale_max > 0 else 0
#                 else:
#                     return (row["Value"] / other_scale_max) * 100 if other_scale_max > 0 else 0
        
#         melted["PlotValue"] = melted.apply(calculate_normalized_plot_value, axis=1)
        
#         def create_display_text(row):
#             raw_val = str(row["RawValue"]).strip()
#             raw_val_lower = raw_val.lower().strip()
            
#             if (raw_val_lower == 'nr' or raw_val.upper() == 'NR' or
#                 'not reached' in raw_val_lower):
#                 return "NR"
#             elif (raw_val_lower == 'ne' or raw_val.upper() == 'NE' or
#                 'not estimable' in raw_val_lower):
#                 return "NE"
#             elif (raw_val_lower in missing_values or pd.isna(raw_val) or raw_val == ''):
#                 return "N/A"
#             else:
#                 cleaned_val = raw_val.upper().replace('MONTHS', '').replace('MONTH', '').replace('MOS', '').strip()
#                 return cleaned_val
        
#         melted["DisplayText"] = melted.apply(create_display_text, axis=1)
        
#         all_treatments = melted['Display_Name'].unique().tolist()
        
#         complete_data = []
#         for metric in available_metrics:
#             metric_data = melted[melted['Metric'] == metric]
#             existing_treatments = metric_data['Display_Name'].tolist()
            
#             complete_data.append(metric_data)
            
#             for treatment in all_treatments:
#                 if treatment not in existing_treatments:
#                     missing_row = pd.DataFrame({
#                         'Display_Name': [treatment],
#                         'Metric': [metric],
#                         'RawValue': [''],
#                         'PlotValue': [0],
#                         'DisplayText': [''],
#                         'MetricType': [metric_data['MetricType'].iloc[0] if not metric_data.empty else 'other']
#                     })
#                     complete_data.append(missing_row)
        
#         melted = pd.concat(complete_data, ignore_index=True)
        
#         colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
#         actual_arms = all_treatments
#         arm_color_map = {name: colors[i % len(colors)] for i, name in enumerate(actual_arms)}
        
#         num_metrics = len(available_metrics)
#         num_treatments = len(actual_arms)
#         metrics_per_row = 6
#         metric_rows = (num_metrics + metrics_per_row - 1) // metrics_per_row
        
#         BASE_HEIGHT_PER_TREATMENT = 35
#         SPACING_PER_SUBPLOT = 80
#         MARGIN_HEIGHT = 120
        
#         subplot_height = (num_treatments * BASE_HEIGHT_PER_TREATMENT) + SPACING_PER_SUBPLOT
#         chart_height = (metric_rows * subplot_height) + MARGIN_HEIGHT
        
#         fig = px.bar(
#             melted,
#             x="PlotValue",
#             y="Display_Name",
#             color="Display_Name",
#             facet_col="Metric",
#             facet_col_wrap=metrics_per_row,
#             orientation="h",
#             text="DisplayText",
#             color_discrete_map=arm_color_map,
#             title=f"Clinical Metrics Comparison"
#         )
        
#         fig.update_traces(
#             textposition="outside",
#             textfont=dict(size=10, color="black"),
#             cliponaxis=False,
#             marker=dict(line=dict(width=1, color='rgba(0,0,0,0.2)')),
#             width=0.6
#         )
        
#         fig.update_layout(
#             height=chart_height,
#             showlegend=False,
#             margin=dict(l=250, r=120, t=80, b=40),
#             plot_bgcolor="white",
#             paper_bgcolor="white",
#             bargap=0.15,
#             bargroupgap=0.1,
#             font=dict(color="black", size=10)
#         )
        
#         fig.update_yaxes(
#             title='',
#             tickfont=dict(size=9, color="black"),
#             automargin=True,
#             tickangle=0,
#             categoryorder='array',
#             categoryarray=list(reversed(actual_arms)),
#             showgrid=False,
#             range=[-0.5, len(actual_arms) - 0.5],
#             dtick=1,
#             type='category',
#             tickmode='array',
#             tickvals=list(range(len(actual_arms))),
#             ticktext=list(reversed(actual_arms))
#         )
        
#         fig.update_xaxes(
#             range=[0, 100],
#             matches=None,
#             showticklabels=False,
#             gridcolor="rgba(0,0,0,0.1)",
#             showgrid=True,
#             zeroline=True,
#             zerolinecolor="rgba(0,0,0,0.2)",
#             title=""
#         )
        
#         fig.for_each_annotation(lambda a: a.update(
#             text=a.text.split("=")[-1], 
#             font=dict(size=11, color="black", weight="bold"),
#             y=a.y + 0.02
#         ))

#         st.plotly_chart(fig, use_container_width=True, key=f"{key_prefix}_chart")

# class ClinicalTrialChatbot:
#     """Enhanced Clinical trial chatbot with visualization capabilities."""
    
#     def __init__(self):
#         self.db_path = "clinical_trials.db"
#         self.db = None
#         self.sql_agent = None
#         self.viz_engine = VisualizationEngine()
#         self.memory = InMemorySaver()  # Updated for v1
#         self.workflow = None
#         self.initialize_components()
    
#     def check_database_exists(self) -> bool:
#         """Check if the clinical trials database exists."""
#         if not os.path.exists(self.db_path):
#             st.error(f"❌ Database file '{self.db_path}' not found in the current directory.")
#             st.write("Please make sure the `clinical_trials.db` file is in the same folder as this app")
#             return False
#         return True
    
#     def initialize_components(self):
#         """Initialize database connection, SQL agent, and workflow."""
#         try:
#             if not os.getenv("OPENAI_API_KEY"):
#                 st.error("❌ OPENAI_API_KEY not found. Please set it in your environment variables.")
#                 st.stop()
            
#             if not self.check_database_exists():
#                 st.stop()
            
#             # Initialize database
#             self.db = SQLDatabase.from_uri(f"sqlite:///{self.db_path}")
            
#             # Initialize LLM - UPDATED for v1
#             llm = ChatOpenAI(model="gpt-4o", temperature=0)
            
#             # Create SQL toolkit
#             toolkit = SQLDatabaseToolkit(db=self.db, llm=llm)
#             tools = toolkit.get_tools()
            
#             # Get system prompt
#             system_prompt = self.get_clinical_trial_system_prompt()
            
#             # Create agent - UPDATED for v1: pass model instance, not string
#             self.sql_agent = create_agent(
#                 llm,
#                 tools=tools,
#                 system_prompt=system_prompt,
#                 checkpointer=self.memory
#             )
            
#             # Create workflow
#             self.workflow = self._create_workflow()
            
#             st.success("✅ Clinical Trial SQL Agent with Visualization initialized successfully!")
            
#         except Exception as e:
#             st.error(f"❌ Error initializing components: {e}")
#             st.stop()
    
#     def _create_workflow(self) -> StateGraph:
#         """Create LangGraph workflow for intelligent visualization."""
#         workflow = StateGraph(GraphState)
        
#         workflow.add_node("sql_query", self._sql_query_node)
#         workflow.add_node("intent_detection", self._intent_detection_node)
#         workflow.add_node("create_dataframe", self._create_dataframe_node)
#         workflow.add_node("finalize_response", self._finalize_response_node)
        
#         workflow.set_entry_point("sql_query")
#         workflow.add_edge("sql_query", "intent_detection")
        
#         workflow.add_conditional_edges(
#             "intent_detection",
#             self._should_visualize,
#             {
#                 "yes": "create_dataframe",
#                 "no": "finalize_response"
#             }
#         )
        
#         workflow.add_edge("create_dataframe", "finalize_response")
#         workflow.add_edge("finalize_response", END)
        
#         return workflow.compile(checkpointer=self.memory)
    
#     def _sql_query_node(self, state: GraphState) -> GraphState:
#         """Node to execute SQL query using the existing SQL agent."""
#         try:
#             config = {
#                 "configurable": {"thread_id": "sql_thread"},
#                 "recursion_limit": 50
#             }
            
#             # Stream through agent execution following v1 pattern
#             final_state = None
#             for event in self.sql_agent.stream(
#                 {"messages": [{"role": "user", "content": state["user_question"]}]},
#                 config,
#                 stream_mode="values"
#             ):
#                 final_state = event
            
#             # Extract final response from completed state
#             if final_state and "messages" in final_state:
#                 messages = final_state["messages"]
#                 if messages:
#                     # Find last AI message with actual content
#                     for msg in reversed(messages):
#                         if hasattr(msg, 'content') and msg.content:
#                             # Skip messages with only tool calls
#                             if hasattr(msg, 'tool_calls') and msg.tool_calls and not msg.content.strip():
#                                 continue
#                             state["sql_response"] = msg.content
#                             return state
                    
#                     # Fallback to last message
#                     last_msg = messages[-1]
#                     state["sql_response"] = last_msg.content if hasattr(last_msg, 'content') else str(last_msg)
#                 else:
#                     state["sql_response"] = "No response generated."
#             else:
#                 state["sql_response"] = "No response generated."
                
#         except Exception as e:
#             state["error"] = f"Error in SQL query: {str(e)}"
#             state["sql_response"] = f"Error processing query: {str(e)}"
        
#         return state
    
#     def _intent_detection_node(self, state: GraphState) -> GraphState:
#         """Node to detect visualization intent."""
#         try:
#             intent = self.viz_engine.check_visualization_necessity(
#                 state["user_question"], 
#                 state["sql_response"]
#             )
#             state["visualization_intent"] = "yes" if intent else "no"
#         except Exception as e:
#             state["error"] = f"Error detecting intent: {str(e)}"
#             state["visualization_intent"] = "no"
        
#         return state
    
#     def _create_dataframe_node(self, state: GraphState) -> GraphState:
#         """Node to create DataFrame for visualization."""
#         try:
#             df_json = self.viz_engine.create_dataframe_from_response(
#                 state["user_question"],
#                 state["sql_response"]
#             )
#             state["dataframe_json"] = df_json
#         except Exception as e:
#             state["error"] = f"Error creating dataframe: {str(e)}"
#             state["dataframe_json"] = None
        
#         return state
    
#     def _finalize_response_node(self, state: GraphState) -> GraphState:
#         """Node to finalize the response."""
#         state["final_response"] = state["sql_response"]
#         return state
    
#     def _should_visualize(self, state: GraphState) -> str:
#         """Conditional function to determine if visualization should be created."""
#         return state.get("visualization_intent", "no")
    
#     def get_clinical_trial_system_prompt(self) -> str:
#         """Get specialized system prompt for clinical trial data - UPDATED FOR NEW SCHEMA."""
#         return """
# You are a specialized AI assistant for analyzing clinical trial data using SQL queries.
# You have access to a comprehensive clinical trial database with the following structure:

# IMPORTANT TERMINOLOGY MAPPING:
# **Line of Therapy (LoT) Variations:**
# - "first line" / "first-line" / "1L" → Look for: "1L", "first-line", "first line", "SCCHN; 1L"
# - "second line" / "second-line" / "2L" → Look for: "2L", "second-line", "second line", "SCCHN; 2L"
# - "third line" / "third-line" / "3L" → Look for: "3L", "third-line", "third line", "SCCHN; 3L"
# - "≥2L" / ">=2L" / "second line or later" → Look for: "≥2L", ">=2L", "SCCHN; ≥2L", "≥2L SCCHN", "SCCHN; ≥2L"
# - **WHERE to search**: therapeutic_areas, additional_therapeutic_area_details, therapeutic_indication_details
# - **CRITICAL**: Line of therapy can appear in ANY of these three columns, sometimes in multiple formats
# - **Format variations you MUST handle**:
#   * "SCCHN; 1L" (semicolon separated)
#   * "1L SCCHN" (LoT before indication)
#   * "SCCHN; ≥2L" (with special character ≥)
#   * "first-line SCCHN" (spelled out)
#   * Just "1L" or "2L" in the text
# - **ALWAYS use OR conditions** to search ALL possible variations across ALL three columns

# **Approval Status Variations:**
# - "approved assets" / "approved regimens" / "approved treatments" → Filter where trial_phase LIKE '%Approved%'
# - Common approval formats: "Approved (US)", "Approved (EU)", "Approved", "Approved (US, EU)"
# - To find ONLY approved (not in development): `trial_phase LIKE '%Approved%'`
# - To EXCLUDE approved (only development): `trial_phase NOT LIKE '%Approved%'`

# **Phase Variations:**
# - "Phase 3" can be written as: "Ph3", "Phase 3", "Phase III", "Ph 3", "Phase 3b"
# - "Phase 2" can be written as: "Ph2", "Phase 2", "Phase II", "Ph 2"
# - "Phase 1/2" can be written as: "Ph1/2", "Phase 1/2", "Ph 1/2"
# - Combined phases: "Ph2/3", "Phase 2/3"

# **Biomarker Variations:**
# - "PD-L1 ≥1" can be: "PD-L1 CPS ≥1", "PD-L1 >=1", "PD-L1 CPS>=1"
# - "PD-L1 ≥20" can be: "PD-L1 CPS ≥20", "PD-L1 >=20"
# - Always search with LIKE and use % wildcards: `biomarkers LIKE '%PD-L1%' AND biomarkers LIKE '%≥1%'`

# DATABASE TABLES:
# 1. **regimens** - Core regimen information
#    - regimen_id (PRIMARY KEY)
#    - regimen_name (Product/Regimen Name)
#    - comparator (Comparator regimen)
#    - keywords
#    - mechanism_of_action (Regimen MoAs)
#    - drug_target (Product/Regimen Target)
#    - description
#    - partnering_details

# 2. **trials** - Trial information
#    - trials_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - trial_acronym (Trial identifier)
#    - trial_phase (Phase of trial)
#    - trial_url
#    - references

# 3. **indications** - Therapeutic indication details
#    - indications_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - therapeutic_areas
#    - therapeutic_indication_details
#    - tumor_histology
#    - additional_therapeutic_area_details
#    - biomarkers

# 4. **outcomes_enrollment** - Patient enrollment data
#    - outcomes_enrollment_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - patients_enrolled_total
#    - patients_enrolled_in_arm
#    - median_follow_up

# 5. **outcomes_efficacy** - Efficacy outcomes
#    - outcomes_efficacy_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - overall_response_rate_percent (ORR)
#    - complete_response_percent (CR)
#    - partial_response_percent (PR)
#    - disease_control_rate_percent (DCR)
#    - complete_response_details
#    - partial_response_details
#    - overall_response_rate_details
#    - disease_control_rate_details

# 6. **outcomes_survival** - Survival data
#    - outcomes_survival_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - median_pfs_months (mPFS)
#    - median_os_months (mOS)
#    - pfs_rate_1_year_percent, pfs_rate_2_year_percent, pfs_rate_3_year_percent, etc.
#    - os_rate_1_year_percent, os_rate_2_year_percent, os_rate_3_year_percent, etc.
#    - pfs_hazard_ratio_and_pvalue
#    - os_hazard_ratio_and_pvalue
#    - pfs_details
#    - os_details

# 7. **outcomes_duration** - Duration of response
#    - outcomes_duration_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - median_duration_of_response_months (mDoR)
#    - duration_of_response_notes

# 8. **outcomes_safety** - Safety data
#    - outcomes_safety_id (PRIMARY KEY)
#    - regimen_id (FOREIGN KEY to regimens)
#    - grade_3_4_treatment_related_aes (Gr 3/4 TRAEs)
#    - grade_3_or_higher_treatment_related_aes (Gr ≥3 TRAEs)
#    - grade_3_4_treatment_emergent_aes (Gr 3/4 TEAEs)
#    - grade_3_or_higher_treatment_emergent_aes (Gr ≥3 TEAEs)
#    - grade_3_4_immune_related_aes (Gr 3/4 irAEs)
#    - grade_3_or_higher_immune_related_aes (Gr ≥3 irAEs)
#    - grade_3_4_adverse_events (Gr 3/4 AEs)
#    - grade_3_or_higher_adverse_events (Gr ≥3 AEs)
#    - any_grade_adverse_events
#    - treatment_related_deaths
#    - all_grade_5_adverse_events
#    - safety_comments

# 9. **developers** - Developer companies
#    - developer_id (PRIMARY KEY)
#    - name (Company name)

# 10. **regimen_developers** - Junction table linking regimens to developers
#     - regimen_id (FOREIGN KEY to regimens)
#     - developer_id (FOREIGN KEY to developers)

# CRITICAL JOIN PATTERN:
# All tables join via regimen_id:
# ```sql
# SELECT r.regimen_name, oe.overall_response_rate_percent, os.median_pfs_months
# FROM regimens r
# LEFT JOIN outcomes_efficacy oe ON r.regimen_id = oe.regimen_id
# LEFT JOIN outcomes_survival os ON r.regimen_id = os.regimen_id
# LEFT JOIN trials t ON r.regimen_id = t.regimen_id
# WHERE ...
# ```

# CLINICAL OUTCOMES DEFINITIONS:
# **EFFICACY:**
# - ORR (overall_response_rate_percent) = Overall Response Rate
# - CR (complete_response_percent) = Complete Response
# - PR (partial_response_percent) = Partial Response
# - DCR (disease_control_rate_percent) = Disease Control Rate
# - mPFS (median_pfs_months) = Median Progression-Free Survival
# - mOS (median_os_months) = Median Overall Survival
# - mDoR (median_duration_of_response_months) = Median Duration of Response

# **SAFETY:**
# - Gr 3/4 TRAEs (grade_3_4_treatment_related_aes) = Grade 3 or 4 Treatment-Related Adverse Events
# - Gr ≥3 TRAEs (grade_3_or_higher_treatment_related_aes) = Grade 3 and above Treatment-Related Adverse Events
# - Gr 3/4 TEAEs (grade_3_4_treatment_emergent_aes) = Grade 3 or 4 Treatment-Emergent Adverse Events
# - Gr ≥3 TEAEs (grade_3_or_higher_treatment_emergent_aes) = Grade 3+ Treatment-Emergent Adverse Events
# - Gr 3/4 irAEs (grade_3_4_immune_related_aes) = Grade 3 or 4 immune-related Adverse Events
# - Gr ≥3 irAEs (grade_3_or_higher_immune_related_aes) = Grade 3+ immune-related Adverse Events

# DATA FORMAT NOTES:
# - All data stored as TEXT preserving original format ("58.3%", "11.5 months", "NR", "Not reached")
# - "NR" or "Not reached" = positive outcome for survival endpoints (median not yet reached)
# - Use LIKE operators for text matching, not exact equals
# - Empty strings ('') represent missing data
# - Use CAST() when performing numeric operations

# QUERY STRATEGY:
# 1. **Always examine schema first** using sql_db_schema tool
# 2. **Identify relevant tables** based on the query
# 3. **Use proper JOINs** via regimen_id
# 4. **Search comprehensively**: Use LIKE with % wildcards for flexible matching
# 5. **Search both regimen_name AND comparator** columns for treatments
# 6. **Check mechanism_of_action and drug_target** for MOA queries
# 7. **Join developers via regimen_developers** table when asking about companies
# 8. **For Line of Therapy queries:**
#    - Search in therapeutic_areas, additional_therapeutic_area_details, AND therapeutic_indication_details
#    - Use multiple LIKE conditions with OR to catch all formats:
#      * "1L", "first-line", "first line", "SCCHN; 1L"
#      * "2L", "second-line", "second line", "SCCHN; 2L", "≥2L SCCHN", "SCCHN; ≥2L"
#    - Example: `WHERE (i.therapeutic_areas LIKE '%1L%' OR i.therapeutic_areas LIKE '%first-line%' OR i.additional_therapeutic_area_details LIKE '%1L%')`
# 9. **For Approval Status queries:**
#    - Filter trial_phase with LIKE '%Approved%'
#    - Can also filter by specific regions: LIKE '%Approved (US)%'
# 10. **Order results meaningfully**
# 11. **Limit appropriately** (10-20 unless specified)


# HANDLING COMPARATOR QUERIES:
# - If molecule name mentioned, check if it's monotherapy
# - If regimen NOT in regimen_name, check comparator column
# - If found in comparator, inform user that specific data is not available for that arm
# - Provide data for the treatment it was compared against instead

# RESPONSE FORMAT:
# 1. Understand question and identify relevant clinical concepts
# 2. Query systematically using comprehensive terminology
# 3. Provide clinical interpretation and context
# 4. Specify data limitations when relevant
# 5. Create tables for comparisons when appropriate
# 6. Give all relevant trial info in response

# CRITICAL REMINDERS:
# - **ALWAYS search line of therapy in ALL THREE columns**: therapeutic_areas, additional_therapeutic_area_details, therapeutic_indication_details
# - **ALWAYS use multiple format variations for LoT with OR conditions**
# - **For "approved assets"**: Filter `trial_phase LIKE '%Approved%'`
# - **For biomarker queries**: Handle special characters with LIKE
# - **When comparing treatments**: Always include BOTH efficacy AND safety
# - **Use sql_db_list_tables and sql_db_schema** tools FIRST if uncertain
# - **ALWAYS JOIN multiple tables** for complete information

# Remember: Handle ANY clinical trial question by mapping user terminology to the database structure and using comprehensive JOINs across relevant tables.
# """
    
#     def process_query(self, question: str) -> tuple[str, Optional[Dict[str, Any]]]:
#         """Process query through the workflow and return response with optional visualization data."""
#         try:
#             initial_state = GraphState(
#                 user_question=question,
#                 sql_response="",
#                 visualization_intent="no",
#                 dataframe_json=None,
#                 visualization_config=None,
#                 final_response="",
#                 error=None
#             )
            
#             config = {"configurable": {"thread_id": "viz_workflow"}}
#             final_state = self.workflow.invoke(initial_state, config)
            
#             viz_data = None
#             if (final_state["visualization_intent"] == "yes" and 
#                 final_state["dataframe_json"] is not None):
                
#                 viz_df = self.viz_engine.get_trial_arms_for_visualization(final_state["dataframe_json"])
                
#                 if not viz_df.empty:
#                     viz_metrics = self.viz_engine.identify_relevant_metrics_from_context(
#                         question, final_state["final_response"], viz_df
#                     )
                    
#                     if viz_metrics:
#                         viz_data = {
#                             'df': viz_df,
#                             'trial_col': 'Display_Name',
#                             'metrics': viz_metrics,
#                             'query': question
#                         }
            
#             return final_state["final_response"], viz_data
            
#         except Exception as e:
#             error_msg = f"Error processing query: {str(e)}"
#             st.error(error_msg)
#             return error_msg, None

# def create_visualization(viz_data: Dict[str, Any], message_idx: int):
#     """Create interactive visualization using Code 2 design pattern."""
#     if not viz_data:
#         return
    
#     df = viz_data['df']
#     default_metrics = viz_data['metrics']
    
#     if df.empty:
#         return
    
#     # Updated metric list for new schema
#     all_possible_metrics = [
#         "overall_response_rate_percent", "complete_response_percent", "partial_response_percent",
#         "disease_control_rate_percent", "median_pfs_months", "median_os_months",
#         "median_duration_of_response_months",
#         "pfs_rate_1_year_percent", "pfs_rate_2_year_percent", "pfs_rate_3_year_percent",
#         "os_rate_1_year_percent", "os_rate_2_year_percent", "os_rate_3_year_percent",
#         "grade_3_4_treatment_related_aes", "grade_3_or_higher_treatment_related_aes",
#         "ORR", "CR", "PR", "DCR", "mPFS", "mOS", "mDoR"
#     ]
    
#     available_metrics = [m for m in all_possible_metrics if m in df.columns and 
#                         df[m].dropna().astype(str).str.strip().str.lower().ne('na').any()]
    
#     if available_metrics:
#         valid_default_metrics = [m for m in default_metrics if m in available_metrics] or available_metrics[:4]
        
#         selected_metrics = st.multiselect(
#             "📈 **Select metrics to compare:**",
#             options=available_metrics, 
#             default=valid_default_metrics,
#             key=f"metrics_selector_{message_idx}"
#         )
        
#         if selected_metrics:
#             viz_engine = st.session_state.chatbot.viz_engine
#             viz_engine.display_bar_charts(df, 'Display_Name', selected_metrics, f"viz_{message_idx}")
#         else:
#             st.warning("⚠️ Please select at least one metric to visualize.")
#     else:
#         st.warning("⚠️ No metrics with valid data are available for visualization.")

# def main():
#     """Main application function."""
    
#     col1, col2, col3 = st.columns([1, 2, 1])
    
#     with col2:
#         st.markdown('<h1 class="main-header">🔬 Clinical Trial AI Assistant</h1>', unsafe_allow_html=True)
    
#     # Initialize chatbot
#     if 'chatbot' not in st.session_state:
#         with st.spinner("Initializing Clinical Trial SQL Agent with Visualization..."):
#             st.session_state.chatbot = ClinicalTrialChatbot()
    
#     if 'messages' not in st.session_state:
#         st.session_state.messages = []
    
#     # Display chat history
#     for i, message in enumerate(st.session_state.messages):
#         with st.chat_message(message["role"]):
#             st.markdown(message["content"])
            
#             if message["role"] == "assistant" and "viz_data" in message:
#                 if message["viz_data"] is not None:
#                     with st.container():
#                         st.markdown('<div class="visualization-container">', unsafe_allow_html=True)
#                         create_visualization(message["viz_data"], i)
#                         st.markdown('</div>', unsafe_allow_html=True)
    
#     # Chat input
#     if prompt := st.chat_input("Ask about clinical trials..."):
#         st.session_state.messages.append({"role": "user", "content": prompt})
        
#         with st.chat_message("user"):
#             st.markdown(prompt)
        
#         with st.chat_message("assistant"):
#             with st.spinner("Analyzing clinical trial data..."):
#                 response, viz_data = st.session_state.chatbot.process_query(prompt)
#                 st.markdown(response)
                
#                 if viz_data is not None:
#                     with st.container():
#                         st.markdown('<div class="visualization-container">', unsafe_allow_html=True)
#                         create_visualization(viz_data, len(st.session_state.messages))
#                         st.markdown('</div>', unsafe_allow_html=True)
        
#         message_data = {
#             "role": "assistant", 
#             "content": response,
#             "viz_data": viz_data
#         }
#         st.session_state.messages.append(message_data)

# if __name__ == "__main__":
#     main()



"""
Clinical Trial SQL Chatbot with Intelligent Visualization using LangGraph
Enhanced version with visualization capabilities using LangGraph nodes and Code 2 visual design.
Updated for new database schema.
"""

import os
import sqlite3
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
import plotly.express as px
from typing import Dict, Any, List, Optional, TypedDict
from dotenv import load_dotenv
import json
import re

# LangChain imports
from langchain_openai import ChatOpenAI
from langchain_community.utilities import SQLDatabase
from langchain_community.agent_toolkits import SQLDatabaseToolkit
from langchain_core.messages import HumanMessage, AIMessage
from langchain_core.prompts import PromptTemplate
from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver

# Load environment variables
load_dotenv()

# Streamlit configuration
st.set_page_config(
    page_title="Clinical Trial AI Assistant",
    page_icon="🔬",
    layout="wide",
    initial_sidebar_state="collapsed"
)

# Custom CSS for clean UI
st.markdown("""
<style>
    .main-header {
        font-size: 2.5rem;
        color: #1f77b4;
        text-align: center;
        margin-bottom: 2rem;
        font-weight: 600;
    }
    .subtitle {
        text-align: center;
        color: #666;
        margin-bottom: 2rem;
        font-size: 1.1rem;
    }
    .css-1d391kg {
        display: none;
    }
    .stChatMessage {
        border-radius: 10px;
        margin-bottom: 1rem;
    }
    .stChatInput > div {
        border-radius: 25px;
    }
    .visualization-container {
        border: 1px solid #ddd;
        border-radius: 10px;
        padding: 1rem;
        margin: 1rem 0;
        background-color: #fafafa;
    }
    .chat-message {
        padding: 1.5rem;
        border-radius: 10px;
        margin-bottom: 1rem;
    }
    .user-message {
        background-color: #e6f3ff;
        margin-left: 20%;
    }
    .assistant-message {
        background-color: #f0f2f6;
        margin-right: 20%;
    }
    .metric-card {
        background-color: white;
        padding: 1rem;
        border-radius: 8px;
        box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        text-align: center;
    }
    .stProgress > div > div > div > div {
        background-color: #1f77b4;
    }
</style>
""", unsafe_allow_html=True)

# State definition for LangGraph
class GraphState(TypedDict):
    user_question: str
    sql_response: str
    visualization_intent: str
    dataframe_json: Optional[str]
    visualization_config: Optional[Dict[str, Any]]
    final_response: str
    error: Optional[str]

class VisualizationEngine:
    """Handles creation of clinical trial visualizations using Code 2 design pattern."""
    
    def __init__(self):
        self.llm = ChatOpenAI(model="gpt-4.1", temperature=0)
        self.llm_small = ChatOpenAI(model="gpt-4.1", temperature=0)

    def create_dataframe_from_response(self, user_question: str, sql_response: str) -> Optional[str]:
        """Create DataFrame JSON from SQL response for visualization with proper NR handling."""
        df_prompt = PromptTemplate.from_template("""
        Extract the key data from this clinical trial response and create a structured DataFrame.
        
        USER QUESTION: {user_question}
        
        SQL RESPONSE: {sql_response}
        
        Create a JSON representation of a pandas DataFrame with the following requirements:
        1. Extract regimen names and their corresponding metrics
        2. Include only numerical metrics that can be visualized (ORR, CR, PR, DCR, PFS, OS, etc.)
        3. Clean percentage values (remove % sign, convert to float)
        4. For survival endpoints (PFS, OS, DoR), preserve "NR" or "Not reached" values EXACTLY as "NR" - do NOT convert to null
        5. Handle other missing values as null
        6. Structure should be: {{"Regimen": [...], "Metric1": [...], "Metric2": [...]}}
        7. Do not round off or change metric values.
                                                 
        CRITICAL: For survival metrics (mPFS, mOS, mDoR), if you see "NR", "Not reached", "NE", or "Not estimable", 
        preserve these EXACTLY as they appear in the output JSON. Do not convert them to null or empty strings.
        
        Example output format:
        {{
            "Regimen": ["Regimen A", "Regimen B", "Regimen C"],
            "ORR": [45.0, 58.3, 47.2],
            "CR": [18.7, 22.0, 22.2],
            "PR": [26.3, 36.3, 25.0],
            "mPFS": [11.5, "NR", "NE"],
            "mOS": ["NR", "NR", 15.8]
        }}
        
        Only return the JSON object, no explanations.
        """)
        
        try:
            response = self.llm.invoke(df_prompt.format(
                user_question=user_question,
                sql_response=sql_response
            ))
            
            content = response.content.strip()
            json_match = re.search(r'\{.*\}', content, re.DOTALL)
            
            if json_match:
                json_str = json_match.group(0)
                
                try:
                    test_data = json.loads(json_str)
                    print(f"JSON validation successful. Keys: {list(test_data.keys())}")
                    
                    for key, values in test_data.items():
                        nr_count = sum(1 for v in values if str(v).upper() == 'NR')
                        if nr_count > 0:
                            print(f"Found {nr_count} NR values in column '{key}': {values}")
                    
                    return json_str
                except json.JSONDecodeError as e:
                    st.error(f"Generated invalid JSON: {e}")
                    return None
            else:
                st.error(f"Could not extract JSON from response: {content}")
                return None
                
        except Exception as e:
            st.error(f"Error creating dataframe: {e}")
            return None
    
    def detect_visualization_intent(self, user_question: str, sql_response: str) -> str:
        """Detect if user wants visualization based on question and response."""
        
        comparison_keywords = ['compare', 'comparison', 'versus', 'vs', 'between', 'across', 'different']
        
        question_lower = user_question.lower()
        response_lower = sql_response.lower()
        
        has_comparison = any(keyword in question_lower for keyword in comparison_keywords)
        percentage_count = response_lower.count('%')
        numeric_pattern_count = len(re.findall(r'\d+\.?\d*%?', sql_response))
        
        if has_comparison and percentage_count > 1:
            return "yes"
        elif numeric_pattern_count > 3:
            return "yes"
        
        intent_prompt = PromptTemplate.from_template("""
        Analyze the user question and SQL response to determine if visualization would be helpful.
        
        USER QUESTION: {user_question}
        
        SQL RESPONSE: {sql_response}
        
        Return "yes" if:
        - User asks for comparison between regimens/trials
        - Response contains multiple numerical values that can be compared
        - Question involves efficacy metrics (ORR, PFS, OS, etc.) for multiple regimens
        - Question asks about trends, rankings, or comparisons
        - Response has tabular data that would benefit from charts
        
        Return "no" if:
        - Question is about single value lookup
        - Response is purely textual explanation
        - No comparative numerical data present
        - User asks for definitions or explanations
        
        Respond with ONLY "yes" or "no", nothing else.
        """)
        
        try:
            response = self.llm_small.invoke(intent_prompt.format(
                user_question=user_question,
                sql_response=sql_response
            ))
            result = response.content.strip().lower()
            return "yes" if "yes" in result else "no"
        except Exception as e:
            st.error(f"Error detecting visualization intent: {e}")
            return "no"
    
    def check_visualization_necessity(self, query: str, response: str) -> bool:
        """Enhanced logic to determine if visualization is needed."""
        query_lower = query.lower()
        response_lower = response.lower()
        
        comparison_indicators = [
            'compare', 'comparison', 'versus', 'vs', 'vs.', 'against',
            'difference', 'better', 'best', 'worse', 'worst', 'superior', 'inferior',
            'efficacy', 'effectiveness', 'performance', 'which', 'what is the'
        ]
        
        has_comparison_intent = any(indicator in query_lower for indicator in comparison_indicators)
        
        trial_indicators = ['trial', 'regimen', 'study', 'phase', 'arm']
        multiple_treatments = sum(1 for indicator in trial_indicators if response_lower.count(indicator) > 1) >= 2
        
        has_structured_data = (
            '|' in response and response.count('|') > 10 or
            response_lower.count('orr') > 1 or
            response_lower.count('pfs') > 1 or
            response_lower.count('%') >= 3
        )
        
        numerical_patterns = [
            r'\d+\.?\d*%',
            r'\d+\.?\d*\s*months?',
            r'\d+\.?\d*\s*mos',
            r'hr[:\s]*\d+\.?\d*',
            r'p[:\s]*[<>=]\s*\d+'
        ]
        
        numerical_metrics = 0
        for pattern in numerical_patterns:
            numerical_metrics += len(re.findall(pattern, response_lower))
        
        has_sufficient_metrics = numerical_metrics >= 3
        
        should_visualize = (
            (has_comparison_intent and (multiple_treatments or has_structured_data)) or
            (has_structured_data and has_sufficient_metrics) or
            (multiple_treatments and has_sufficient_metrics)
        )
        
        return should_visualize
    
    def get_trial_arms_for_visualization(self, df_json: str) -> pd.DataFrame:
        """Convert JSON dataframe for visualization."""
        try:
            if not df_json or df_json.strip() == "":
                return pd.DataFrame()
                
            data = json.loads(df_json)
            df = pd.DataFrame(data)
            
            if df.empty:
                return pd.DataFrame()
            
            treatment_col = df.columns[0] if len(df.columns) > 0 else 'Regimen'
            
            if treatment_col in df.columns:
                df['Display_Name'] = df[treatment_col].apply(lambda x: str(x)[:70])
            else:
                df['Display_Name'] = df.iloc[:, 0].apply(lambda x: str(x)[:70])
            
            return df
            
        except json.JSONDecodeError as e:
            st.error(f"JSON decode error: {e}")
            return pd.DataFrame()
        except Exception as e:
            st.error(f"Error processing visualization data: {e}")
            return pd.DataFrame()
    
    def identify_relevant_metrics_from_context(self, query: str, response: str, df: pd.DataFrame) -> List[str]:
        """Enhanced metric identification to include all available clinical metrics."""
        potential_metrics = []
        
        # Updated metric patterns for new schema
        clinical_metric_patterns = [
            'overall_response_rate_percent', 'complete_response_percent', 'partial_response_percent',
            'disease_control_rate_percent', 'median_pfs_months', 'median_os_months',
            'median_duration_of_response_months',
            'pfs_rate_1_year_percent', 'pfs_rate_2_year_percent', 'pfs_rate_3_year_percent',
            'pfs_rate_4_year_percent', 'pfs_rate_5_year_percent',
            'os_rate_1_year_percent', 'os_rate_2_year_percent', 'os_rate_3_year_percent',
            'os_rate_4_year_percent', 'os_rate_5_year_percent',
            'grade_3_4_treatment_related_aes', 'grade_3_or_higher_treatment_related_aes',
            'grade_3_or_higher_treatment_emergent_aes', 'grade_3_4_treatment_emergent_aes',
            'grade_3_or_higher_immune_related_aes', 'grade_3_4_immune_related_aes',
            'treatment_related_deaths', 'all_grade_5_adverse_events',
            'ORR', 'CR', 'PR', 'DCR', 'mPFS', 'mOS', 'mDoR'
        ]
        
        for col in df.columns:
            col_lower = col.lower()
            
            skip_patterns = ['id', 'name', 'url', 'note', 'comment', 'source', 'tag', 
                           'display_name', 'regimen', 'trial', 'acronym', 'developer', 
                           'phase', 'biomarker', 'histology', 'indication', 'details']
            
            if any(skip in col_lower for skip in skip_patterns):
                continue
            
            if col in clinical_metric_patterns:
                potential_metrics.append(col)
                continue
            
            metric_keywords = [
                'orr', 'cr', 'pr', 'dcr', 'pfs', 'os', 'dor', 'rate', 'hr', 'survival',
                'response', 'trae', 'teae', 'aes', 'death', 'follow', 'median',
                'grade', 'gr', 'adverse', 'toxic', 'safety', 'percent'
            ]
            
            if any(keyword in col_lower for keyword in metric_keywords):
                non_empty_count = df[col].dropna().astype(str).str.strip()
                non_empty_count = non_empty_count[non_empty_count != ''].shape[0]
                
                if non_empty_count > 0:
                    potential_metrics.append(col)
        
        if not potential_metrics:
            return []
        
        response_metrics = []
        response_lower = response.lower()
        
        for metric in potential_metrics:
            metric_lower = metric.lower().replace('_', ' ')
            
            if metric_lower in response_lower or metric.lower() in response_lower:
                response_metrics.append(metric)
        
        if response_metrics:
            final_metrics = response_metrics[:8]
        else:
            priority_order = [
                'ORR', 'overall_response_rate_percent',
                'mPFS', 'median_pfs_months',
                'mOS', 'median_os_months',
                'CR', 'complete_response_percent',
                'PR', 'partial_response_percent',
                'DCR', 'disease_control_rate_percent',
                'grade_3_4_treatment_related_aes',
                'grade_3_or_higher_treatment_related_aes',
                'pfs_rate_1_year_percent', 'pfs_rate_2_year_percent',
                'os_rate_1_year_percent', 'os_rate_2_year_percent',
                'mDoR', 'median_duration_of_response_months'
            ]
            
            final_metrics = []
            for priority_metric in priority_order:
                if priority_metric in potential_metrics:
                    final_metrics.append(priority_metric)
                if len(final_metrics) >= 6:
                    break
            
            if len(final_metrics) < 4:
                remaining = [m for m in potential_metrics if m not in final_metrics][:4-len(final_metrics)]
                final_metrics.extend(remaining)
        
        print(f"Available columns in df: {list(df.columns)}")
        print(f"Identified potential metrics: {potential_metrics}")
        print(f"Final selected metrics: {final_metrics}")
        
        return final_metrics
    
    def display_bar_charts(self, df: pd.DataFrame, trial_col: str, metric_cols: List[str], key_prefix: str = ""):
        """Display bar charts with constant bar thickness regardless of number of treatments."""
        if df.empty:
            st.info("No data available for visualization")
            return
        
        if 'Display_Name' not in df.columns:
            df['Display_Name'] = df[trial_col].apply(lambda x: str(x)[:70])
        
        df_viz = df.copy()
        
        available_metrics = [col for col in metric_cols if col in df_viz.columns]
        if not available_metrics:
            st.info("No metrics available for visualization")
            return
        
        months_metrics = [
            'median_pfs_months', 'median_os_months', 'median_duration_of_response_months',
            'median_follow_up', 'mpfs', 'mos', 'mdor', 'mfu'
        ]
        
        percentage_metrics = [
            'overall_response_rate_percent', 'complete_response_percent', 'partial_response_percent',
            'disease_control_rate_percent', 'pfs_rate', 'os_rate', 'orr', 'cr', 'pr', 'dcr',
            'grade', 'aes', 'adverse'
        ]
        
        melted = pd.melt(df_viz[['Display_Name'] + available_metrics], 
                        id_vars='Display_Name',
                        var_name="Metric", 
                        value_name="RawValue")
        
        melted["RawValue"] = melted["RawValue"].astype(str).str.strip()
        
        missing_values = {"", "na", "n/a", "nan", "none", "null", "not available"}
        not_reached_values = {"nr", "not reached", "not_reached", "notreached", "not-reached"}
        not_estimable_values = {"ne", "not estimable", "not_estimable", "notestimable", "not-estimable"}
        
        melted["RawValue_lower"] = melted["RawValue"].str.lower().str.strip()
        melted["IsMissing"] = melted["RawValue_lower"].isin(missing_values)
        melted["IsNotReached"] = melted["RawValue_lower"].isin(not_reached_values)
        melted["IsNotEstimable"] = melted["RawValue_lower"].isin(not_estimable_values)
        
        melted["Value"] = melted["RawValue"].str.replace('%', '', regex=False)
        melted["Value"] = melted["Value"].str.replace('months', '', regex=False)
        melted["Value"] = melted["Value"].str.replace('mos', '', regex=False)
        melted["Value"] = melted["Value"].str.extract(r'([\d.]+)', expand=False)
        melted["Value"] = pd.to_numeric(melted["Value"], errors='coerce')
        
        def get_metric_type(metric_name):
            metric_lower = metric_name.lower().strip()
            if any(month_metric in metric_lower for month_metric in months_metrics):
                return 'months'
            elif any(pct_metric in metric_lower for pct_metric in percentage_metrics):
                return 'percentage'
            else:
                return 'other'
        
        melted["MetricType"] = melted["Metric"].apply(get_metric_type)
        
        months_data = melted[(melted["MetricType"] == "months") & (~melted["Value"].isna())]
        percentage_data = melted[(melted["MetricType"] == "percentage") & (~melted["Value"].isna())]
        other_data = melted[(melted["MetricType"] == "other") & (~melted["Value"].isna())]
        
        months_max = months_data["Value"].max() if not months_data.empty else 100
        months_scale_max = months_max * 1.1
        
        percentage_max = percentage_data["Value"].max() if not percentage_data.empty else 100
        percentage_scale_max = min(percentage_max * 1.1, 100)
        
        other_max = other_data["Value"].max() if not other_data.empty else 100
        other_scale_max = other_max * 1.1
        
        def calculate_normalized_plot_value(row):
            if row["IsMissing"] or row["IsNotReached"] or row["IsNotEstimable"]:
                return 2
            elif pd.isna(row["Value"]):
                return 0
            else:
                if row["MetricType"] == "months":
                    return (row["Value"] / months_scale_max) * 100 if months_scale_max > 0 else 0
                elif row["MetricType"] == "percentage":
                    return (row["Value"] / percentage_scale_max) * 100 if percentage_scale_max > 0 else 0
                else:
                    return (row["Value"] / other_scale_max) * 100 if other_scale_max > 0 else 0
        
        melted["PlotValue"] = melted.apply(calculate_normalized_plot_value, axis=1)
        
        def create_display_text(row):
            raw_val = str(row["RawValue"]).strip()
            raw_val_lower = raw_val.lower().strip()
            
            if (raw_val_lower == 'nr' or raw_val.upper() == 'NR' or
                'not reached' in raw_val_lower):
                return "NR"
            elif (raw_val_lower == 'ne' or raw_val.upper() == 'NE' or
                'not estimable' in raw_val_lower):
                return "NE"
            elif (raw_val_lower in missing_values or pd.isna(raw_val) or raw_val == ''):
                return "N/A"
            else:
                cleaned_val = raw_val.upper().replace('MONTHS', '').replace('MONTH', '').replace('MOS', '').strip()
                return cleaned_val
        
        melted["DisplayText"] = melted.apply(create_display_text, axis=1)
        
        all_treatments = melted['Display_Name'].unique().tolist()
        
        complete_data = []
        for metric in available_metrics:
            metric_data = melted[melted['Metric'] == metric]
            existing_treatments = metric_data['Display_Name'].tolist()
            
            complete_data.append(metric_data)
            
            for treatment in all_treatments:
                if treatment not in existing_treatments:
                    missing_row = pd.DataFrame({
                        'Display_Name': [treatment],
                        'Metric': [metric],
                        'RawValue': [''],
                        'PlotValue': [0],
                        'DisplayText': [''],
                        'MetricType': [metric_data['MetricType'].iloc[0] if not metric_data.empty else 'other']
                    })
                    complete_data.append(missing_row)
        
        melted = pd.concat(complete_data, ignore_index=True)
        
        colors = ['#1f77b4', '#ff7f0e', '#2ca02c', '#d62728', '#9467bd', '#8c564b', '#e377c2', '#7f7f7f', '#bcbd22', '#17becf']
        
        actual_arms = all_treatments
        arm_color_map = {name: colors[i % len(colors)] for i, name in enumerate(actual_arms)}
        
        num_metrics = len(available_metrics)
        num_treatments = len(actual_arms)
        metrics_per_row = 6
        metric_rows = (num_metrics + metrics_per_row - 1) // metrics_per_row
        
        BASE_HEIGHT_PER_TREATMENT = 35
        SPACING_PER_SUBPLOT = 80
        MARGIN_HEIGHT = 120
        
        subplot_height = (num_treatments * BASE_HEIGHT_PER_TREATMENT) + SPACING_PER_SUBPLOT
        chart_height = (metric_rows * subplot_height) + MARGIN_HEIGHT
        
        fig = px.bar(
            melted,
            x="PlotValue",
            y="Display_Name",
            color="Display_Name",
            facet_col="Metric",
            facet_col_wrap=metrics_per_row,
            orientation="h",
            text="DisplayText",
            color_discrete_map=arm_color_map,
            title=f"Clinical Metrics Comparison"
        )
        
        fig.update_traces(
            textposition="outside",
            textfont=dict(size=10, color="black"),
            cliponaxis=False,
            marker=dict(line=dict(width=1, color='rgba(0,0,0,0.2)')),
            width=0.6
        )
        
        fig.update_layout(
            height=chart_height,
            showlegend=False,
            margin=dict(l=250, r=120, t=80, b=40),
            plot_bgcolor="white",
            paper_bgcolor="white",
            bargap=0.15,
            bargroupgap=0.1,
            font=dict(color="black", size=10)
        )
        
        fig.update_yaxes(
            title='',
            tickfont=dict(size=9, color="black"),
            automargin=True,
            tickangle=0,
            categoryorder='array',
            categoryarray=list(reversed(actual_arms)),
            showgrid=False,
            range=[-0.5, len(actual_arms) - 0.5],
            dtick=1,
            type='category',
            tickmode='array',
            tickvals=list(range(len(actual_arms))),
            ticktext=list(reversed(actual_arms))
        )
        
        fig.update_xaxes(
            range=[0, 100],
            matches=None,
            showticklabels=False,
            gridcolor="rgba(0,0,0,0.1)",
            showgrid=True,
            zeroline=True,
            zerolinecolor="rgba(0,0,0,0.2)",
            title=""
        )
        
        fig.for_each_annotation(lambda a: a.update(
            text=a.text.split("=")[-1], 
            font=dict(size=11, color="black", weight="bold"),
            y=a.y + 0.02
        ))

        st.plotly_chart(fig, use_container_width=True, key=f"{key_prefix}_chart")

class ClinicalTrialChatbot:
    """Enhanced Clinical trial chatbot with visualization capabilities."""
    
    def __init__(self):
        self.db_path = "clinical_trials.db"
        self.db = None
        self.sql_agent = None
        self.viz_engine = VisualizationEngine()
        self.memory = MemorySaver()
        self.workflow = None
        self.initialize_components()
    
    def check_database_exists(self) -> bool:
        """Check if the clinical trials database exists."""
        if not os.path.exists(self.db_path):
            st.error(f"❌ Database file '{self.db_path}' not found in the current directory.")
            st.write("Please make sure the `clinical_trials.db` file is in the same folder as this app")
            return False
        return True
    
    def initialize_components(self):
        """Initialize database connection, SQL agent, and workflow."""
        try:
            if not os.getenv("OPENAI_API_KEY"):
                st.error("❌ OPENAI_API_KEY not found. Please set it in your environment variables.")
                st.stop()
            
            if not self.check_database_exists():
                st.stop()
            
            self.db = SQLDatabase.from_uri(f"sqlite:///{self.db_path}")
            
            llm = ChatOpenAI(model="gpt-4.1", temperature=0)
            
            toolkit = SQLDatabaseToolkit(db=self.db, llm=llm)
            tools = toolkit.get_tools()
            
            system_prompt = self.get_clinical_trial_system_prompt()
            
            from langgraph.prebuilt import create_react_agent
            self.sql_agent = create_react_agent(
                llm, 
                tools, 
                prompt=system_prompt,
                checkpointer=self.memory
            )
            
            self.workflow = self._create_workflow()
            
            st.success("✅ Clinical Trial SQL Agent with Visualization initialized successfully!")
            
        except Exception as e:
            st.error(f"❌ Error initializing components: {e}")
            st.stop()
    
    def _create_workflow(self) -> StateGraph:
        """Create LangGraph workflow for intelligent visualization."""
        workflow = StateGraph(GraphState)
        
        workflow.add_node("sql_query", self._sql_query_node)
        workflow.add_node("intent_detection", self._intent_detection_node)
        workflow.add_node("create_dataframe", self._create_dataframe_node)
        workflow.add_node("finalize_response", self._finalize_response_node)
        
        workflow.set_entry_point("sql_query")
        workflow.add_edge("sql_query", "intent_detection")
        
        workflow.add_conditional_edges(
            "intent_detection",
            self._should_visualize,
            {
                "yes": "create_dataframe",
                "no": "finalize_response"
            }
        )
        
        workflow.add_edge("create_dataframe", "finalize_response")
        workflow.add_edge("finalize_response", END)
        
        return workflow.compile(checkpointer=self.memory)
    
    def _sql_query_node(self, state: GraphState) -> GraphState:
        """Node to execute SQL query using the existing SQL agent."""
        try:
            config = {"configurable": {"thread_id": "sql_thread"}}
            
            messages = []
            for step in self.sql_agent.stream(
                {"messages": [{"role": "user", "content": state["user_question"]}]},
                config,
                stream_mode="values"
            ):
                messages = step["messages"]
            
            if messages and len(messages) > 0:
                final_message = messages[-1]
                sql_response = final_message.content if hasattr(final_message, 'content') else str(final_message)
                state["sql_response"] = sql_response
            else:
                state["sql_response"] = "No response generated."
                
        except Exception as e:
            state["error"] = f"Error in SQL query: {str(e)}"
            state["sql_response"] = f"Error processing query: {str(e)}"
        
        return state
    
    def _intent_detection_node(self, state: GraphState) -> GraphState:
        """Node to detect visualization intent."""
        try:
            intent = self.viz_engine.check_visualization_necessity(
                state["user_question"], 
                state["sql_response"]
            )
            state["visualization_intent"] = "yes" if intent else "no"
        except Exception as e:
            state["error"] = f"Error detecting intent: {str(e)}"
            state["visualization_intent"] = "no"
        
        return state
    
    def _create_dataframe_node(self, state: GraphState) -> GraphState:
        """Node to create DataFrame for visualization."""
        try:
            df_json = self.viz_engine.create_dataframe_from_response(
                state["user_question"],
                state["sql_response"]
            )
            state["dataframe_json"] = df_json
        except Exception as e:
            state["error"] = f"Error creating dataframe: {str(e)}"
            state["dataframe_json"] = None
        
        return state
    
    def _finalize_response_node(self, state: GraphState) -> GraphState:
        """Node to finalize the response."""
        state["final_response"] = state["sql_response"]
        return state
    
    def _should_visualize(self, state: GraphState) -> str:
        """Conditional function to determine if visualization should be created."""
        return state.get("visualization_intent", "no")
    
    def get_clinical_trial_system_prompt(self) -> str:
        """Get specialized system prompt for clinical trial data - UPDATED FOR NEW SCHEMA."""
        return """
You are a specialized AI assistant for analyzing clinical trial data using SQL queries.
You have access to a comprehensive clinical trial database with the following structure:

IMPORTANT TERMINOLOGY MAPPING:
**Line of Therapy (LoT) Variations:**
- "first line" / "first-line" / "1L" → Look for: "1L", "first-line", "first line", "SCCHN; 1L"
- "second line" / "second-line" / "2L" → Look for: "2L", "second-line", "second line", "SCCHN; 2L"
- "third line" / "third-line" / "3L" → Look for: "3L", "third-line", "third line", "SCCHN; 3L"
- "≥2L" / ">=2L" / "second line or later" → Look for: "≥2L", ">=2L", "SCCHN; ≥2L", "≥2L SCCHN", "SCCHN; ≥2L"
- **WHERE to search**: therapeutic_areas, additional_therapeutic_area_details, therapeutic_indication_details
- **CRITICAL**: Line of therapy can appear in ANY of these three columns, sometimes in multiple formats
- **Format variations you MUST handle**:
  * "SCCHN; 1L" (semicolon separated)
  * "1L SCCHN" (LoT before indication)
  * "SCCHN; ≥2L" (with special character ≥)
  * "first-line SCCHN" (spelled out)
  * Just "1L" or "2L" in the text
- **ALWAYS use OR conditions** to search ALL possible variations across ALL three columns

**Approval Status Variations:**
- "approved assets" / "approved regimens" / "approved treatments" → Filter where trial_phase LIKE '%Approved%'
- Common approval formats: "Approved (US)", "Approved (EU)", "Approved", "Approved (US, EU)"
- To find ONLY approved (not in development): `trial_phase LIKE '%Approved%'`
- To EXCLUDE approved (only development): `trial_phase NOT LIKE '%Approved%'`

**Phase Variations:**
- "Phase 3" can be written as: "Ph3", "Phase 3", "Phase III", "Ph 3", "Phase 3b"
- "Phase 2" can be written as: "Ph2", "Phase 2", "Phase II", "Ph 2"
- "Phase 1/2" can be written as: "Ph1/2", "Phase 1/2", "Ph 1/2"
- Combined phases: "Ph2/3", "Phase 2/3"

**Biomarker Variations:**
- "PD-L1 ≥1" can be: "PD-L1 CPS ≥1", "PD-L1 >=1", "PD-L1 CPS>=1"
- "PD-L1 ≥20" can be: "PD-L1 CPS ≥20", "PD-L1 >=20"
- Always search with LIKE and use % wildcards: `biomarkers LIKE '%PD-L1%' AND biomarkers LIKE '%≥1%'`

DATABASE TABLES:
1. **regimens** - Core regimen information
   - regimen_id (PRIMARY KEY)
   - regimen_name (Product/Regimen Name)
   - comparator (Comparator regimen)
   - keywords
   - mechanism_of_action (Regimen MoAs)
   - drug_target (Product/Regimen Target)
   - description
   - partnering_details

2. **trials** - Trial information
   - trials_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - trial_acronym (Trial identifier)
   - trial_phase (Phase of trial)
   - trial_url
   - references

3. **indications** - Therapeutic indication details
   - indications_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - therapeutic_areas
   - therapeutic_indication_details
   - tumor_histology
   - additional_therapeutic_area_details
   - biomarkers

4. **outcomes_enrollment** - Patient enrollment data
   - outcomes_enrollment_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - patients_enrolled_total
   - patients_enrolled_in_arm
   - median_follow_up

5. **outcomes_efficacy** - Efficacy outcomes
   - outcomes_efficacy_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - overall_response_rate_percent (ORR)
   - complete_response_percent (CR)
   - partial_response_percent (PR)
   - disease_control_rate_percent (DCR)
   - complete_response_details
   - partial_response_details
   - overall_response_rate_details
   - disease_control_rate_details

6. **outcomes_survival** - Survival data
   - outcomes_survival_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - median_pfs_months (mPFS)
   - median_os_months (mOS)
   - pfs_rate_1_year_percent, pfs_rate_2_year_percent, pfs_rate_3_year_percent, etc.
   - os_rate_1_year_percent, os_rate_2_year_percent, os_rate_3_year_percent, etc.
   - pfs_hazard_ratio_and_pvalue
   - os_hazard_ratio_and_pvalue
   - pfs_details
   - os_details

7. **outcomes_duration** - Duration of response
   - outcomes_duration_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - median_duration_of_response_months (mDoR)
   - duration_of_response_notes

8. **outcomes_safety** - Safety data
   - outcomes_safety_id (PRIMARY KEY)
   - regimen_id (FOREIGN KEY to regimens)
   - grade_3_4_treatment_related_aes (Gr 3/4 TRAEs)
   - grade_3_or_higher_treatment_related_aes (Gr ≥3 TRAEs)
   - grade_3_4_treatment_emergent_aes (Gr 3/4 TEAEs)
   - grade_3_or_higher_treatment_emergent_aes (Gr ≥3 TEAEs)
   - grade_3_4_immune_related_aes (Gr 3/4 irAEs)
   - grade_3_or_higher_immune_related_aes (Gr ≥3 irAEs)
   - grade_3_4_adverse_events (Gr 3/4 AEs)
   - grade_3_or_higher_adverse_events (Gr ≥3 AEs)
   - any_grade_adverse_events
   - treatment_related_deaths
   - all_grade_5_adverse_events
   - safety_comments

9. **developers** - Developer companies
   - developer_id (PRIMARY KEY)
   - name (Company name)

10. **regimen_developers** - Junction table linking regimens to developers
    - regimen_id (FOREIGN KEY to regimens)
    - developer_id (FOREIGN KEY to developers)

CRITICAL JOIN PATTERN:
All tables join via regimen_id:
```sql
SELECT r.regimen_name, oe.overall_response_rate_percent, os.median_pfs_months
FROM regimens r
LEFT JOIN outcomes_efficacy oe ON r.regimen_id = oe.regimen_id
LEFT JOIN outcomes_survival os ON r.regimen_id = os.regimen_id
LEFT JOIN trials t ON r.regimen_id = t.regimen_id
WHERE ...
```

CLINICAL OUTCOMES DEFINITIONS:
**EFFICACY:**
- ORR (overall_response_rate_percent) = Overall Response Rate
- CR (complete_response_percent) = Complete Response
- PR (partial_response_percent) = Partial Response
- DCR (disease_control_rate_percent) = Disease Control Rate
- mPFS (median_pfs_months) = Median Progression-Free Survival
- mOS (median_os_months) = Median Overall Survival
- mDoR (median_duration_of_response_months) = Median Duration of Response

**SAFETY:**
- Gr 3/4 TRAEs (grade_3_4_treatment_related_aes) = Grade 3 or 4 Treatment-Related Adverse Events
- Gr ≥3 TRAEs (grade_3_or_higher_treatment_related_aes) = Grade 3 and above Treatment-Related Adverse Events
- Gr 3/4 TEAEs (grade_3_4_treatment_emergent_aes) = Grade 3 or 4 Treatment-Emergent Adverse Events
- Gr ≥3 TEAEs (grade_3_or_higher_treatment_emergent_aes) = Grade 3+ Treatment-Emergent Adverse Events
- Gr 3/4 irAEs (grade_3_4_immune_related_aes) = Grade 3 or 4 immune-related Adverse Events
- Gr ≥3 irAEs (grade_3_or_higher_immune_related_aes) = Grade 3+ immune-related Adverse Events

DATA FORMAT NOTES:
- All data stored as TEXT preserving original format ("58.3%", "11.5 months", "NR", "Not reached")
- "NR" or "Not reached" = positive outcome for survival endpoints (median not yet reached)
- Use LIKE operators for text matching, not exact equals
- Empty strings ('') represent missing data
- Use CAST() when performing numeric operations

QUERY STRATEGY:
1. **Always examine schema first** using sql_db_schema tool
2. **Identify relevant tables** based on the query
3. **Use proper JOINs** via regimen_id
4. **Search comprehensively**: Use LIKE with % wildcards for flexible matching
5. **Search both regimen_name AND comparator** columns for treatments
6. **Check mechanism_of_action and drug_target** for MOA queries
7. **Join developers via regimen_developers** table when asking about companies
8. **For Line of Therapy queries:**
   - Search in therapeutic_areas, additional_therapeutic_area_details, AND therapeutic_indication_details
   - Use multiple LIKE conditions with OR to catch all formats:
     * "1L", "first-line", "first line", "SCCHN; 1L"
     * "2L", "second-line", "second line", "SCCHN; 2L", "≥2L SCCHN", "SCCHN; ≥2L"
   - Example: `WHERE (i.therapeutic_areas LIKE '%1L%' OR i.therapeutic_areas LIKE '%first-line%' OR i.additional_therapeutic_area_details LIKE '%1L%')`
9. **For Approval Status queries:**
   - Filter trial_phase with LIKE '%Approved%'
   - Can also filter by specific regions: LIKE '%Approved (US)%'
10. **Order results meaningfully**
11. **Limit appropriately** (10-20 unless specified)


HANDLING COMPARATOR QUERIES:
- If molecule name mentioned, check if it's monotherapy
- If regimen NOT in regimen_name, check comparator column
- If found in comparator, inform user that specific data is not available for that arm
- Provide data for the treatment it was compared against instead

RESPONSE FORMAT:
1. Understand question and identify relevant clinical concepts
2. Query systematically using comprehensive terminology
3. Provide clinical interpretation and context
4. Specify data limitations when relevant
5. Create tables for comparisons when appropriate
6. Give all relevant trial info in response

CRITICAL REMINDERS:
- **ALWAYS search line of therapy in ALL THREE columns**: therapeutic_areas, additional_therapeutic_area_details, therapeutic_indication_details
- **ALWAYS use multiple format variations for LoT with OR conditions**
- **For "approved assets"**: Filter `trial_phase LIKE '%Approved%'`
- **For biomarker queries**: Handle special characters with LIKE
- **When comparing treatments**: Always include BOTH efficacy AND safety
- **Use sql_db_list_tables and sql_db_schema** tools FIRST if uncertain
- **ALWAYS JOIN multiple tables** for complete information

Remember: Handle ANY clinical trial question by mapping user terminology to the database structure and using comprehensive JOINs across relevant tables.
"""
    
    def process_query(self, question: str) -> tuple[str, Optional[Dict[str, Any]]]:
        """Process query through the workflow and return response with optional visualization data."""
        try:
            initial_state = GraphState(
                user_question=question,
                sql_response="",
                visualization_intent="no",
                dataframe_json=None,
                visualization_config=None,
                final_response="",
                error=None
            )
            
            config = {"configurable": {"thread_id": "viz_workflow"}}
            final_state = self.workflow.invoke(initial_state, config)
            
            viz_data = None
            if (final_state["visualization_intent"] == "yes" and 
                final_state["dataframe_json"] is not None):
                
                viz_df = self.viz_engine.get_trial_arms_for_visualization(final_state["dataframe_json"])
                
                if not viz_df.empty:
                    viz_metrics = self.viz_engine.identify_relevant_metrics_from_context(
                        question, final_state["final_response"], viz_df
                    )
                    
                    if viz_metrics:
                        viz_data = {
                            'df': viz_df,
                            'trial_col': 'Display_Name',
                            'metrics': viz_metrics,
                            'query': question
                        }
            
            return final_state["final_response"], viz_data
            
        except Exception as e:
            error_msg = f"Error processing query: {str(e)}"
            st.error(error_msg)
            return error_msg, None

def create_visualization(viz_data: Dict[str, Any], message_idx: int):
    """Create interactive visualization using Code 2 design pattern."""
    if not viz_data:
        return
    
    df = viz_data['df']
    default_metrics = viz_data['metrics']
    
    if df.empty:
        return
    
    # Updated metric list for new schema
    all_possible_metrics = [
        "overall_response_rate_percent", "complete_response_percent", "partial_response_percent",
        "disease_control_rate_percent", "median_pfs_months", "median_os_months",
        "median_duration_of_response_months",
        "pfs_rate_1_year_percent", "pfs_rate_2_year_percent", "pfs_rate_3_year_percent",
        "os_rate_1_year_percent", "os_rate_2_year_percent", "os_rate_3_year_percent",
        "grade_3_4_treatment_related_aes", "grade_3_or_higher_treatment_related_aes",
        "ORR", "CR", "PR", "DCR", "mPFS", "mOS", "mDoR"
    ]
    
    available_metrics = [m for m in all_possible_metrics if m in df.columns and 
                        df[m].dropna().astype(str).str.strip().str.lower().ne('na').any()]
    
    if available_metrics:
        valid_default_metrics = [m for m in default_metrics if m in available_metrics] or available_metrics[:4]
        
        selected_metrics = st.multiselect(
            "📈 **Select metrics to compare:**",
            options=available_metrics, 
            default=valid_default_metrics,
            key=f"metrics_selector_{message_idx}"
        )
        
        if selected_metrics:
            viz_engine = st.session_state.chatbot.viz_engine
            viz_engine.display_bar_charts(df, 'Display_Name', selected_metrics, f"viz_{message_idx}")
        else:
            st.warning("⚠️ Please select at least one metric to visualize.")
    else:
        st.warning("⚠️ No metrics with valid data are available for visualization.")

def main():
    """Main application function."""
    
    col1, col2, col3 = st.columns([1, 2, 1])
    

    with col2:
        st.markdown('<h1 class="main-header">🔬 Clinical Trial AI Assistant</h1>', unsafe_allow_html=True)

    
    if 'chatbot' not in st.session_state:
        with st.spinner("Initializing Clinical Trial SQL Agent with Visualization..."):
            st.session_state.chatbot = ClinicalTrialChatbot()
    
    if 'messages' not in st.session_state:
        st.session_state.messages = []
    
    for i, message in enumerate(st.session_state.messages):
        with st.chat_message(message["role"]):
            st.markdown(message["content"])
            
            if message["role"] == "assistant" and "viz_data" in message:
                if message["viz_data"] is not None:
                    with st.container():
                        st.markdown('<div class="visualization-container">', unsafe_allow_html=True)
                        create_visualization(message["viz_data"], i)
                        st.markdown('</div>', unsafe_allow_html=True)
    
    if prompt := st.chat_input("Ask about clinical trials..."):
        st.session_state.messages.append({"role": "user", "content": prompt})
        
        with st.chat_message("user"):
            st.markdown(prompt)
        
        with st.chat_message("assistant"):
            with st.spinner("Analyzing clinical trial data..."):
                response, viz_data = st.session_state.chatbot.process_query(prompt)
                st.markdown(response)
                
                if viz_data is not None:
                    with st.container():
                        st.markdown('<div class="visualization-container">', unsafe_allow_html=True)
                        create_visualization(viz_data, len(st.session_state.messages))
                        st.markdown('</div>', unsafe_allow_html=True)
        
        message_data = {
            "role": "assistant", 
            "content": response,
            "viz_data": viz_data
        }
        st.session_state.messages.append(message_data)

if __name__ == "__main__":
    main()