#!/usr/bin/env python3
"""
Parse labs.md to extract specialization fields and professors data.
Output: postech_labs_specializations.jsonl
"""

import json
import re
from pathlib import Path
from typing import List, Dict, Optional


def parse_labs_md(file_path: str) -> List[Dict]:
    """Parse labs.md and extract specialization fields."""
    with open(file_path, 'r', encoding='utf-8') as f:
        content = f.read()
    
    specializations = []
    
    # Define departments and their specialization section patterns
    departments = {
        "Mathematics": "수학과",
        "Physics": "물리학과",
        "Chemistry": "화학과",
        "Bioscience": "생명과학과",
        "Materials Science and Engineering": "신소재공학과",
        "Mechanical Engineering": "기계공학과",
        "Industrial & Management Engineering": "산업경영공학과",
        "Electrical Engineering": "전자전기공학과",
        "Computer Science": "컴퓨터공학과",
        "Chemical Engineering": "화학공학과",
        "Environmental Engineering": "환경공학부",
        "AI Graduate School": "인공지능대학원",
        "Advanced Materials Science": "첨단재료과학부",
        "Advanced Nuclear Engineering": "첨단원자력공학부",
        "Systems Life Engineering": "시스템생명공학부",
    }
    
    # For each department, find the "3. 전공 분야" section
    for dept_key, dept_name in departments.items():
        # Find department start position
        dept_pos = content.find(dept_name)
        if dept_pos == -1:
            continue
        
        # Find next department to set boundary
        remaining_content = content[dept_pos:]
        next_dept_pos = float('inf')
        for other_name in departments.values():
            if other_name == dept_name:
                continue
            pos = remaining_content.find(other_name)
            if pos > 0:
                next_dept_pos = min(next_dept_pos, pos)
        
        if next_dept_pos == float('inf'):
            dept_content = remaining_content
        else:
            dept_content = remaining_content[:next_dept_pos]
        
        # Find "3. 전공 분야" section
        section_start = dept_content.find("3. 전공 분야")
        if section_start == -1:
            continue
        
        section_content = dept_content[section_start:]
        
        # Remove excessive whitespace and normalize
        lines = section_content.split('\n')
        
        current_specialization = None
        current_fields = []
        current_professors = []
        
        for line in lines:
            line = line.strip()
            
            # Skip empty lines and section headers that appear to be next sections
            if not line or line.startswith(("1. ", "2. ", "3. 전형", "■", "4. ")):
                if line.startswith("4. "):
                    break
                continue
            
            # Skip metadata lines
            if line.startswith("※"):
                continue
            
            # Parse specialization data
            # Different formats for different departments
            if '세부전공분야' in line or '전공분야' in line:
                # Header line, skip
                continue
            
            # Try to identify professor lists (typically Korean names or researcher groups)
            # Save previous specialization
            if current_specialization and current_professors:
                spec_obj = {
                    "department": dept_key,
                    "specialization": current_specialization,
                    "fields": current_fields if current_fields else [],
                    "professors": current_professors
                }
                specializations.append(spec_obj)
                current_fields = []
                current_professors = []
            
            # Check if line contains professor names (multiple Korean names separated by comma)
            if re.search(r'[가-힣]+[가-힣\s,]*$', line):  # Looks like professor list
                # Extract specialization name and details before professor list
                parts = re.split(r'(?=[가-힣]+(?:\s|,|$))', line)
                if len(parts) > 1:
                    spec_name = parts[0].strip()
                    prof_str = line[len(parts[0]):].strip()
                    
                    if spec_name and prof_str:
                        current_specialization = spec_name
                        current_professors = [p.strip() for p in prof_str.split(',') if p.strip()]
                else:
                    # Just professor names
                    current_professors = [p.strip() for p in line.split(',') if p.strip()]
            else:
                # Line with field descriptions
                if current_specialization is None and line and not line.startswith(('□', '○', '•')):
                    current_specialization = line
                elif line:
                    current_fields.append(line)
        
        # Save last specialization
        if current_specialization and current_professors:
            spec_obj = {
                "department": dept_key,
                "specialization": current_specialization,
                "fields": current_fields,
                "professors": current_professors
            }
            specializations.append(spec_obj)
    
    return specializations


def save_to_jsonl(data: List[Dict], output_path: str):
    """Save specialization data to JSONL format."""
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        for item in data:
            f.write(json.dumps(item, ensure_ascii=False) + '\n')
    
    print(f"✅ Saved {len(data)} specialization records to {output_path}")


def main():
    labs_md_path = "/workspaces/2026-UGRP/labs.md"
    output_path = "/workspaces/2026-UGRP/data/processed/postech/labs/postech_labs_specializations.jsonl"
    
    print("📖 Parsing labs.md...")
    specializations = parse_labs_md(labs_md_path)
    
    print(f"📊 Extracted {len(specializations)} specialization records")
    
    if specializations:
        print("\n📝 Sample records:")
        for spec in specializations[:3]:
            print(f"  {spec['department']}: {spec['specialization']}")
            print(f"    Professors: {', '.join(spec['professors'][:3])}...")
    
    save_to_jsonl(specializations, output_path)
    print("\n✨ Done!")


if __name__ == "__main__":
    main()
