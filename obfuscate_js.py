
import os
import subprocess
import logging
from shutil import which

logger = logging.getLogger(__name__)

def check_javascript_obfuscator():
    """Check if javascript-obfuscator is installed"""
    return which('javascript-obfuscator') is not None

def obfuscate_js_file(input_file, output_file):
    """Obfuscate a single JavaScript file"""
    if not os.path.exists(input_file):
        logger.error(f"Input file {input_file} does not exist")
        return False

    try:
        # More lenient obfuscation settings
        command = [
            'javascript-obfuscator',
            input_file,
            '--output', output_file,
            '--compact', 'true',
            '--string-array', 'true',
            '--string-array-encoding', 'rc4',
            '--disable-console-output', 'false',
            '--control-flow-flattening', 'false',
            '--dead-code-injection', 'false',
            '--identifier-names-generator', 'hexadecimal'
        ]
        
        result = subprocess.run(
            command,
            capture_output=True,
            text=True,
            check=False  # Don't raise exception on error
        )
        
        if result.returncode != 0:
            logger.error(f"Obfuscation error for {input_file}: {result.stderr}")
            return False
            
        return os.path.exists(output_file) and os.path.getsize(output_file) > 0
        
    except Exception as e:
        logger.error(f"Failed to obfuscate {input_file}: {str(e)}")
        return False

def obfuscate_js_files():
    """Obfuscate all JavaScript files"""
    if not check_javascript_obfuscator():
        logger.error("javascript-obfuscator not found. Installing...")
        try:
            subprocess.run('npm install -g javascript-obfuscator',
                       shell=True,
                       check=True)
        except subprocess.CalledProcessError as e:
            logger.error(f"Failed to install javascript-obfuscator: {e}")
            return False

    static_js_dir = 'static/js'
    os.makedirs(f'{static_js_dir}/dist', exist_ok=True)

    files_to_obfuscate = ['main.js', 'razorpay.js']
    successful_obfuscations = 0

    for file in files_to_obfuscate:
        input_path = f'{static_js_dir}/{file}'
        output_path = f'{static_js_dir}/dist/{file}'
        if obfuscate_js_file(input_path, output_path):
            successful_obfuscations += 1
            logger.info(f"Successfully obfuscated {file}")
        else:
            logger.error(f"Failed to obfuscate {file}")

    if successful_obfuscations == len(files_to_obfuscate):
        logger.info("All JavaScript files obfuscated successfully!")
        return True
    else:
        logger.error(
            f"Only {successful_obfuscations} out of {len(files_to_obfuscate)} JavaScript files were obfuscated."
        )
        return False

if __name__ == "__main__":
    obfuscate_js_files()
