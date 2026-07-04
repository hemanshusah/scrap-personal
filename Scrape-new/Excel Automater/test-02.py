import streamlit as st
import requests
import json
from openpyxl import Workbook
from openpyxl.styles import PatternFill, Font, Alignment, Border, Side
from openpyxl.utils import get_column_letter
import io

#to run use streamlit run test-02.py

class ExcelGenerator:
    def __init__(self, api_key):
        self.api_key = api_key
        self.api_url = "https://api.anthropic.com/v1/messages"
        self.headers = {
            "Content-Type": "application/json",
            "x-api-key": self.api_key,
            "anthropic-version": "2024-01-01"  # Updated API version
        }

    def generate_content(self, prompt):
        """Generate content using Claude API via direct HTTP request"""
        try:
            payload = {
                "model": "claude-3-sonnet-20240229",
                "max_tokens": 4096,
                "system": "You are a helpful assistant that generates structured Excel content.",
                "messages": [{
                    "role": "user",
                    "content": f"""Generate content for an Excel spreadsheet based on this prompt: {prompt}. 
                    Return the data in a JSON format with these properties:
                    1. sheets: array of sheet objects with name and data (data should be a list of dictionaries)
                    2. styling: object with color schemes and formatting
                    3. title: string for the workbook title
                    Make it visually appealing and professional.
                    
                    Example format:
                    {{
                        "title": "Content Calendar",
                        "sheets": [
                            {{
                                "name": "Schedule",
                                "data": [
                                    {{"Date": "2024-01-01", "Content": "New Year Post", "Platform": "Instagram"}},
                                    {{"Date": "2024-01-02", "Content": "Product Launch", "Platform": "LinkedIn"}}
                                ]
                            }}
                        ],
                        "styling": {{
                            "colors": {{
                                "header": "1F4E79",
                                "background": "EBF1F5",
                                "text": "000000",
                                "border": "4F81BD"
                            }}
                        }}
                    }}"""
                }]
            }

            response = requests.post(self.api_url, headers=self.headers, json=payload)
            
            if response.status_code != 200:
                error_detail = response.json() if response.text else "No error details available"
                raise Exception(f"API request failed with status {response.status_code}. Details: {error_detail}")
            
            result = response.json()
            if 'content' not in result or not result['content']:
                raise ValueError("No content in API response")
                
            return json.loads(result['content'][0]['text'])
            
        except requests.exceptions.RequestException as e:
            raise Exception(f"Network error: {str(e)}")
        except json.JSONDecodeError as e:
            raise ValueError(f"Invalid JSON response: {str(e)}")
        except Exception as e:
            raise Exception(f"Unexpected error: {str(e)}")

    def apply_styling(self, ws, styling):
        """Apply styling to worksheet"""
        try:
            header_fill = PatternFill(start_color=styling['colors']['header'].replace('#', ''),
                                    end_color=styling['colors']['header'].replace('#', ''),
                                    fill_type='solid')
            
            cell_fill = PatternFill(start_color=styling['colors']['background'].replace('#', ''),
                                   end_color=styling['colors']['background'].replace('#', ''),
                                   fill_type='solid')
            
            border = Border(
                left=Side(style='thin', color=styling['colors']['border'].replace('#', '')),
                right=Side(style='thin', color=styling['colors']['border'].replace('#', '')),
                top=Side(style='thin', color=styling['colors']['border'].replace('#', '')),
                bottom=Side(style='thin', color=styling['colors']['border'].replace('#', ''))
            )

            # Apply styles to header row
            for cell in ws[1]:
                cell.fill = header_fill
                cell.font = Font(bold=True, color="FFFFFF")
                cell.alignment = Alignment(horizontal='center', vertical='center')
                cell.border = border

            # Apply styles to data cells
            for row in ws.iter_rows(min_row=2):
                for cell in row:
                    cell.fill = cell_fill
                    cell.font = Font(color=styling['colors']['text'].replace('#', ''))
                    cell.alignment = Alignment(horizontal='center', vertical='center')
                    cell.border = border

            # Adjust column widths
            for column in ws.columns:
                max_length = 0
                column_letter = get_column_letter(column[0].column)
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                ws.column_dimensions[column_letter].width = max_length + 2

        except Exception as e:
            raise Exception(f"Error applying styles: {str(e)}")

    def create_excel(self, content):
        """Create Excel file from generated content"""
        try:
            wb = Workbook()
            wb.remove(wb.active)  # Remove default sheet
            
            for sheet in content['sheets']:
                ws = wb.create_sheet(sheet['name'])
                
                if not sheet['data']:
                    raise ValueError(f"No data provided for sheet {sheet['name']}")
                
                # Add headers
                headers = list(sheet['data'][0].keys())
                for col, header in enumerate(headers, 1):
                    ws.cell(row=1, column=col, value=header)
                
                # Add data
                for row, data_dict in enumerate(sheet['data'], 2):
                    for col, key in enumerate(headers, 1):
                        ws.cell(row=row, column=col, value=data_dict[key])
                
                self.apply_styling(ws, content['styling'])
            
            excel_buffer = io.BytesIO()
            wb.save(excel_buffer)
            excel_buffer.seek(0)
            
            return excel_buffer, content['title']
            
        except Exception as e:
            raise Exception(f"Error creating Excel file: {str(e)}")

def main():
    st.set_page_config(page_title="Excel Generator", page_icon="📊")
    st.title("Excel Generator")

    with st.container():
        st.markdown("""
        ### Instructions:
        1. Enter your Claude API Key
        2. Type your prompt (e.g., "Create a social media content calendar for next month")
        3. Click Generate Excel to create your spreadsheet
        """)

    # API Key input
    api_key = st.text_input("Enter your Claude API Key:", type="password")
    
    # Prompt input
    prompt = st.text_area("Enter your prompt:", 
                         placeholder="e.g., Create a social media content calendar")
    
    if st.button("Generate Excel", disabled=not (api_key and prompt)):
        try:
            with st.spinner("Generating your Excel file..."):
                generator = ExcelGenerator(api_key)
                st.info("Generating content...")
                content = generator.generate_content(prompt)
                st.info("Creating Excel file...")
                excel_buffer, title = generator.create_excel(content)
                
                st.download_button(
                    label="📥 Download Excel File",
                    data=excel_buffer,
                    file_name=f"{title}.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
                
                st.success("✨ Excel file generated successfully!")
                
        except Exception as e:
            st.error(f"❌ An error occurred: {str(e)}")
            if "status 400" in str(e):
                st.error("Please check if your API key is valid and has the necessary permissions.")

if __name__ == "__main__":
    main()