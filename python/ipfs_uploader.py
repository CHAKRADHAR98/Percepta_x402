import os
import json
from pinatapy import PinataPy
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

class IPFSUploader:
    """Upload data to IPFS via Pinata"""
    
    def __init__(self):
        self.api_key = os.getenv('PINATA_API_KEY')
        self.secret_key = os.getenv('PINATA_SECRET_KEY')
        
        if not self.api_key or not self.secret_key:
            raise ValueError("Pinata credentials not found in environment")
        
        self.pinata = PinataPy(self.api_key, self.secret_key)
    
    def upload_json(self, data: dict, filename: str) -> str:
        """Upload JSON data to IPFS"""
        try:
            # Save to temp file
            temp_path = f"temp/{filename}"
            with open(temp_path, 'w') as f:
                json.dump(data, f, indent=2)
            
            # Upload to Pinata
            result = self.pinata.pin_file_to_ipfs(
                temp_path,
                options={
                    'pinataMetadata': {
                        'name': filename,
                        'keyvalues': {
                            'type': 'percepta_output',
                            'format': 'json'
                        }
                    }
                }
            )
            
            # Cleanup
            os.remove(temp_path)
            
            ipfs_hash = result['IpfsHash']
            print(f"✅ Uploaded to IPFS: {ipfs_hash}")
            
            return ipfs_hash
            
        except Exception as e:
            print(f"❌ IPFS upload failed: {e}")
            raise
    
    def get_gateway_url(self, ipfs_hash: str) -> str:
        """Get Pinata gateway URL"""
        return f"https://gateway.pinata.cloud/ipfs/{ipfs_hash}"