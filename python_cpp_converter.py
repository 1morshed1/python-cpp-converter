# imports
import os
import io
import sys
from dotenv import load_dotenv
from openai import OpenAI
import gradio as gr
import subprocess
import tempfile
from pathlib import Path

# environment
load_dotenv(override=True)
openai_api_key = os.getenv('OPENAI_API_KEY', '')

# initialize models
openai = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=openai_api_key)
OPENAI_MODEL1 = "deepseek/deepseek-chat-v3-0324:free"
OPENAI_MODEL2 = "qwen/qwen3-coder:free"

# Default Python example code
default_python_code = '''# Example: Calculate factorial
def factorial(n):
    if n <= 1:
        return 1
    return n * factorial(n - 1)

for i in range(1, 11):
    print(f"Factorial of {i} is {factorial(i)}")
'''

system_message = """You are an assistant that reimplements Python code in high performance C++ for Ubuntu 24. 
Respond only with C++ code; use comments sparingly and do not provide any explanation other than occasional comments. 
The C++ response needs to produce an identical output in the fastest possible time."""

def user_prompt_for(python):
    user_prompt = """Rewrite this Python code in C++ with the fastest possible implementation that produces identical output in the least time. 
Respond only with C++ code; do not explain your work other than a few comments. 
Pay attention to number types to ensure no int overflows. Remember to #include all necessary C++ packages such as iomanip.

"""
    user_prompt += python
    return user_prompt

def messages_for(python):
    return [
        {"role": "system", "content": system_message},
        {"role": "user", "content": user_prompt_for(python)}
    ]

def write_output(cpp):
    """Write C++ code to file, cleaning up markdown formatting"""
    code = cpp.replace("```cpp", "").replace("```c++", "").replace("```", "").strip()
    with open("optimized.cpp", "w") as f:
        f.write(code)
    return code

def optimize_with_model(python, model_name):
    """Convert Python to C++ using specified model"""
    if not python.strip():
        return "Please provide Python code to convert."
    
    try:
        model = OPENAI_MODEL1 if model_name == "DeepSeek" else OPENAI_MODEL2
        
        stream = openai.chat.completions.create(
            model=model, 
            messages=messages_for(python), 
            stream=True,
            max_tokens=4000,
            temperature=0.1
        )
        
        reply = ""
        for chunk in stream:
            fragment = chunk.choices[0].delta.content or ""
            reply += fragment
        
        cpp_code = write_output(reply)
        return cpp_code
        
    except Exception as e:
        return f"Error during conversion: {str(e)}"

def execute_python(code):
    """Execute Python code and capture output"""
    if not code.strip():
        return "No Python code provided."
    
    try:
        # Capture both stdout and stderr
        old_stdout = sys.stdout
        old_stderr = sys.stderr
        stdout_capture = io.StringIO()
        stderr_capture = io.StringIO()
        
        sys.stdout = stdout_capture
        sys.stderr = stderr_capture
        
        # Create a safe execution environment
        exec_globals = {
            '__builtins__': __builtins__,
            'print': print,
            'range': range,
            'len': len,
            'str': str,
            'int': int,
            'float': float,
            'list': list,
            'dict': dict,
            'tuple': tuple,
            'set': set,
        }
        
        exec(code, exec_globals)
        
        output = stdout_capture.getvalue()
        error_output = stderr_capture.getvalue()
        
        result = output
        if error_output:
            result += f"\nErrors:\n{error_output}"
            
        return result if result else "Code executed successfully (no output)"
        
    except Exception as e:
        return f"Python execution error: {str(e)}"
    finally:
        sys.stdout = old_stdout
        sys.stderr = old_stderr

def execute_cpp(code):
    """Compile and execute C++ code"""
    if not code.strip():
        return "No C++ code provided."
    
    # Use temporary directory for compilation
    with tempfile.TemporaryDirectory() as temp_dir:
        cpp_file = Path(temp_dir) / "optimized.cpp"
        exe_file = Path(temp_dir) / "optimized"
        
        try:
            # Write C++ code to temporary file
            with open(cpp_file, "w") as f:
                f.write(code)
            
            # Compile with optimized settings
            compile_cmd = [
                "g++", 
                "-w",  # Suppress warnings
                "-O3",  # High optimization (safer than -Ofast)
                "-std=c++17", 
                "-march=native",  # CPU-specific optimizations
                "-mtune=native",  # CPU-specific tuning
                "-flto",  # Link-time optimization
                "-o", str(exe_file),
                str(cpp_file)
            ]
            
            compile_result = subprocess.run(
                compile_cmd, 
                check=True, 
                text=True, 
                capture_output=True,
                timeout=30  # Prevent hanging
            )
            
            # Run the compiled executable
            run_result = subprocess.run(
                [str(exe_file)], 
                check=True, 
                text=True, 
                capture_output=True,
                timeout=10  # Prevent infinite loops
            )
            
            return run_result.stdout if run_result.stdout else "Program executed successfully (no output)"
            
        except subprocess.TimeoutExpired:
            return "Error: Compilation or execution timed out"
        except subprocess.CalledProcessError as e:
            error_msg = f"Compilation or runtime error:\n"
            if e.stderr:
                error_msg += f"Error output: {e.stderr}\n"
            if e.stdout:
                error_msg += f"Standard output: {e.stdout}"
            return error_msg
        except Exception as e:
            return f"Unexpected error: {str(e)}"

# Custom CSS for better styling
css = """
.python-output {
    background-color: #1e3a8a !important;
    color: white !important;
    font-family: 'Courier New', monospace !important;
}
.cpp-output {
    background-color: #065f46 !important;
    color: white !important;
    font-family: 'Courier New', monospace !important;
}
.code-input {
    font-family: 'Courier New', monospace !important;
}
"""

# Gradio interface
with gr.Blocks(css=css, title="Python to C++ Converter") as ui:
    gr.Markdown("# 🐍➡️🔧 Python to C++ High-Performance Converter")
    gr.Markdown("Convert Python code to optimized C++ and compare execution results.")
    
    with gr.Row():
        with gr.Column():
            python_input = gr.Code(
                label="Python Code", 
                value=default_python_code, 
                language="python",
                lines=15,
                elem_classes=["code-input"]
            )
        with gr.Column():
            cpp_output = gr.Code(
                label="Generated C++ Code", 
                language="cpp",
                lines=15,
                elem_classes=["code-input"]
            )
    
    with gr.Row():
        model_selector = gr.Dropdown(
            ["DeepSeek", "Qwen"], 
            label="Select AI Model", 
            value="DeepSeek",
            info="Choose the model for Python to C++ conversion"
        )
        convert_btn = gr.Button("🔄 Convert to C++", variant="primary", size="lg")
    
    with gr.Row():
        python_run_btn = gr.Button("▶️ Run Python", variant="secondary")
        cpp_run_btn = gr.Button("⚡ Run C++", variant="secondary")
        clear_btn = gr.Button("🗑️ Clear Results", variant="secondary")
    
    with gr.Row():
        with gr.Column():
            python_result = gr.Textbox(
                label="Python Output", 
                lines=8,
                elem_classes=["python-output"],
                interactive=False
            )
        with gr.Column():
            cpp_result = gr.Textbox(
                label="C++ Output", 
                lines=8,
                elem_classes=["cpp-output"],
                interactive=False
            )
    
    # Event handlers
    convert_btn.click(
        optimize_with_model, 
        inputs=[python_input, model_selector], 
        outputs=[cpp_output]
    )
    
    python_run_btn.click(
        execute_python, 
        inputs=[python_input], 
        outputs=[python_result]
    )
    
    cpp_run_btn.click(
        execute_cpp, 
        inputs=[cpp_output], 
        outputs=[cpp_result]
    )
    
    clear_btn.click(
        lambda: ("", ""),
        outputs=[python_result, cpp_result]
    )

if __name__ == "__main__":
    ui.launch(inbrowser=True, share=False)