import os
import unittest
import zipfile
import csv
import re

# We will define the parser functions right inside the test file or import them from app.py.
# To keep it self-contained, let's write the parser logic in app.py and import it here.
# Let's write a mock-up of the parser functions first, then we'll save the app.py version.

def parse_run_name(run_name):
    # Strip extension if any
    name, ext = os.path.splitext(run_name)
    
    # Try Format B first (since it is more specific with double underscore and 12-digit datetime)
    match_b = re.match(r"^(.+)_([^_]+)_([^_]+)__(\d{12})_(PASS|FAIL)(.*)$", name, re.IGNORECASE)
    if match_b:
        customer = match_b.group(1)
        part_num_3rd = match_b.group(2)
        serial = match_b.group(3)
        datetime_str = match_b.group(4)
        status = match_b.group(5).upper()
        suffix = match_b.group(6)
        
        # Format date: MMDDYYYYHHMM -> YYYY-MM-DD HH:MM
        month = datetime_str[0:2]
        day = datetime_str[2:4]
        year = datetime_str[4:8]
        hour = datetime_str[8:10]
        minute = datetime_str[10:12]
        formatted_date = f"{year}-{month}-{day} {hour}:{minute}"
        
        return {
            "customer": customer,
            "part_num_3rd": part_num_3rd,
            "serial": serial,
            "date_time": formatted_date,
            "raw_date": datetime_str[0:8],
            "raw_time": datetime_str[8:12],
            "status": status,
            "file_ext": ext,
            "suffix": suffix
        }
        
    # Try Format A
    match_a = re.match(r"^(.+)_([^_]+)_([^_]+)_(\d{8})_(\d{4})_(PASS|FAIL)(.*)$", name, re.IGNORECASE)
    if match_a:
        customer = match_a.group(1)
        part_num_3rd = match_a.group(2)
        serial = match_a.group(3)
        date_str = match_a.group(4)
        time_str = match_a.group(5)
        status = match_a.group(6).upper()
        suffix = match_a.group(7)
        
        # Format date: MMDDYYYY -> YYYY-MM-DD
        # Time: HHMM -> HH:MM
        month = date_str[0:2]
        day = date_str[2:4]
        year = date_str[4:]
        hour = time_str[0:2]
        minute = time_str[2:4]
        formatted_date = f"{year}-{month}-{day} {hour}:{minute}"
        
        return {
            "customer": customer,
            "part_num_3rd": part_num_3rd,
            "serial": serial,
            "date_time": formatted_date,
            "raw_date": date_str,
            "raw_time": time_str,
            "status": status,
            "file_ext": ext,
            "suffix": suffix
        }
        
    # Fallback to split-based parsing for backward compatibility
    parts = name.split('_')
    if len(parts) >= 6:
        pass_fail = parts[-1].upper()
        if pass_fail in ("PASS", "FAIL"):
            time_str = parts[-2]
            date_str = parts[-3]
            serial = parts[-4]
            part_num_3rd = parts[-5]
            customer = "_".join(parts[:-5])
            
            if len(date_str) == 8 and len(time_str) == 4:
                month = date_str[0:2]
                day = date_str[2:4]
                year = date_str[4:]
                hour = time_str[0:2]
                minute = time_str[2:4]
                formatted_date = f"{year}-{month}-{day} {hour}:{minute}"
            else:
                formatted_date = f"Unknown ({date_str} {time_str})"
                
            return {
                "customer": customer,
                "part_num_3rd": part_num_3rd,
                "serial": serial,
                "date_time": formatted_date,
                "raw_date": date_str,
                "raw_time": time_str,
                "status": pass_fail,
                "file_ext": ext,
                "suffix": ""
            }
            
    return None

def parse_single_row(row):
    if not row:
        return None
    first_col = row[0].strip()
    if not first_col:
        return None
        
    # Check if it is a pg2 step row (lengths between 3 and 5, with result in row[2])
    if len(row) >= 3 and len(row) < 6:
        result_col = row[2].strip().upper()
        if "PASS" in result_col:
            result = "PASS"
        elif "FAIL" in result_col:
            result = "FAIL"
        else:
            return None
            
        return {
            "type": "step",
            "name": first_col.strip(".").strip(),
            "low_limit": "---N/A---",
            "high_limit": "---N/A---",
            "expected": "---N/A---",
            "measured": row[1].strip(),
            "result": result,
            "raw_result": row[2].strip()
        }
        
    # Check if it is a section header (starts and ends with "..")
    is_section = first_col.startswith("..") and first_col.endswith("..")
    if is_section:
        section_name = first_col.strip(".").strip()
        return {
            "type": "section",
            "name": section_name
        }
        
    # Check if it is a pg3/pg4 step row (len(row) >= 6)
    if len(row) >= 6:
        raw_result = row[5].strip().upper()
        if "PASS" in raw_result:
            result = "PASS"
        elif "FAIL" in raw_result:
            result = "FAIL"
        else:
            return None
            
        return {
            "type": "step",
            "name": first_col,
            "low_limit": row[1].strip(),
            "high_limit": row[2].strip(),
            "expected": row[3].strip(),
            "measured": row[4].strip(),
            "result": result,
            "raw_result": row[5].strip()
        }
        
    return None

def parse_csv_rows(csv_text_or_lines):
    steps = []
    reader = csv.reader(csv_text_or_lines)
    for row in reader:
        parsed = parse_single_row(row)
        if parsed:
            steps.append(parsed)
    return steps

def page_sort_key(filename):
    match = re.search(r'_pg(\d+)', filename, re.IGNORECASE)
    if match:
        return (0, int(match.group(1)), filename)
    return (1, 0, filename)

def read_all_csvs_from_zip(zip_path):
    results = []
    with zipfile.ZipFile(zip_path, 'r') as z:
        names = sorted(z.namelist(), key=page_sort_key)
        for name in names:
            if name.lower().endswith('.csv'):
                content = z.read(name).decode('utf-8-sig', errors='ignore')
                results.append(content.splitlines())
    return results

def read_all_csvs_from_folder(folder_path):
    results = []
    try:
        names = os.listdir(folder_path)
    except Exception:
        return results
    names = sorted(names, key=page_sort_key)
    for name in names:
        if name.lower().endswith('.csv'):
            filepath = os.path.join(folder_path, name)
            try:
                with open(filepath, 'r', encoding='utf-8-sig', errors='ignore') as f:
                    results.append(f.readlines())
            except Exception:
                pass
    return results

def read_all_loose_csvs(path):
    results = []
    parent_dir = os.path.dirname(path)
    filename = os.path.basename(path)
    name, ext = os.path.splitext(filename)
    
    meta = parse_run_name(filename)
    if meta and meta.get("suffix"):
        suffix = meta["suffix"]
        base_name = name[:-len(suffix)]
    else:
        base_name = re.sub(r'_pg\d+$', '', name, flags=re.IGNORECASE)
        
    try:
        siblings = os.listdir(parent_dir)
    except Exception:
        siblings = [filename]
        
    matched_files = []
    for s in siblings:
        if s.lower().endswith('.csv'):
            s_name, _ = os.path.splitext(s)
            s_meta = parse_run_name(s)
            if s_meta and s_meta.get("suffix"):
                s_base = s_name[:-len(s_meta["suffix"])]
            else:
                s_base = re.sub(r'_pg\d+$', '', s_name, flags=re.IGNORECASE)
                
            if s_base.lower() == base_name.lower():
                matched_files.append(s)
                
    matched_files = sorted(matched_files, key=page_sort_key)
    
    for f in matched_files:
        filepath = os.path.join(parent_dir, f)
        try:
            with open(filepath, 'r', encoding='utf-8-sig', errors='ignore') as file:
                results.append(file.readlines())
        except Exception:
            pass
    return results

def scan_data_logs(parent_path):
    if not os.path.exists(parent_path):
        return []
        
    runs = []
    # Level 1: Part Number (e.g. TF80418)
    try:
        p1_items = os.listdir(parent_path)
    except Exception as e:
        print(f"Error reading parent path: {e}")
        return []

    for p1 in p1_items:
        p1_path = os.path.join(parent_path, p1)
        if not os.path.isdir(p1_path):
            continue
            
        # Level 2: Date (e.g. Tuesday_June 09_2026)
        try:
            p2_items = os.listdir(p1_path)
        except Exception:
            continue

        for p2 in p2_items:
            p2_path = os.path.join(p1_path, p2)
            if not os.path.isdir(p2_path):
                continue
                
            # Level 3: Zip files, folders, or loose CSV files
            try:
                p3_items = os.listdir(p2_path)
            except Exception:
                continue

            for p3 in p3_items:
                p3_path = os.path.join(p2_path, p3)
                
                is_zip = zipfile.is_zipfile(p3_path)
                is_dir = os.path.isdir(p3_path)
                is_csv = p3_path.lower().endswith('.csv')
                
                if not (is_zip or is_dir or is_csv):
                    continue
                    
                meta = parse_run_name(p3)
                if not meta:
                    continue
                    
                meta["part_number"] = p1
                meta["path"] = p3_path
                meta["is_zip"] = is_zip
                
                # Read steps
                steps = []
                try:
                    all_lines = []
                    if is_zip:
                        all_lines = read_all_csvs_from_zip(p3_path)
                    elif is_dir:
                        all_lines = read_all_csvs_from_folder(p3_path)
                    elif is_csv:
                        all_lines = read_all_loose_csvs(p3_path)
                        
                    if all_lines:
                        for line_set in all_lines:
                            steps.extend(parse_csv_rows(line_set))
                except Exception as e:
                    print(f"Error parsing steps for {p3}: {e}")
                    
                meta["steps"] = steps
                runs.append(meta)
                
    # Consolidate/merge duplicate runs (e.g. from loose page CSV files)
    merged_runs = {}
    for r in runs:
        key = (r["customer"], r["part_num_3rd"], r["serial"], r["date_time"], r["status"])
        if key not in merged_runs:
            merged_runs[key] = r
        else:
            existing = merged_runs[key]
            if len(r["steps"]) > len(existing["steps"]):
                existing["steps"] = r["steps"]
                existing["path"] = r["path"]
                existing["is_zip"] = r["is_zip"]
                existing["file_ext"] = r["file_ext"]
                if "suffix" in r:
                    existing["suffix"] = r["suffix"]
                    
    runs = list(merged_runs.values())

    # Calculate cumulative tests per serial number
    serial_counts = {}
    for r in runs:
        s = r["serial"]
        serial_counts[s] = serial_counts.get(s, 0) + 1
        
    for r in runs:
        r["cumulative_tests"] = serial_counts[r["serial"]]
        
    return runs

class TestParser(unittest.TestCase):
    def test_run_name_parsing(self):
        filename = "Siemens_80418_099257_06092026_0535_PASS.zip"
        res = parse_run_name(filename)
        self.assertIsNotNone(res)
        self.assertEqual(res["customer"], "Siemens")
        self.assertEqual(res["part_num_3rd"], "80418")
        self.assertEqual(res["serial"], "099257")
        self.assertEqual(res["date_time"], "2026-06-09 05:35")
        self.assertEqual(res["status"], "PASS")

        # Test Format B parsing
        filename_b = "Siemens_80405_000000__022320261503_FAIL_pg2.csv"
        res_b = parse_run_name(filename_b)
        self.assertIsNotNone(res_b)
        self.assertEqual(res_b["customer"], "Siemens")
        self.assertEqual(res_b["part_num_3rd"], "80405")
        self.assertEqual(res_b["serial"], "000000")
        self.assertEqual(res_b["date_time"], "2026-02-23 15:03")
        self.assertEqual(res_b["status"], "FAIL")
        self.assertEqual(res_b["suffix"], "_pg2")

    def test_scan_directory(self):
        runs = scan_data_logs("mock_data")
        self.assertEqual(len(runs), 5)
        
        # Group runs by serial number to verify cumulative counts
        counts = {}
        for r in runs:
            counts[r["serial"]] = r["cumulative_tests"]
            
        self.assertEqual(counts["099257"], 3)
        self.assertEqual(counts["123456"], 1)
        self.assertEqual(counts["099301"], 1)
        
        # Verify run content for the failing unzipped run
        fail_run = next(r for r in runs if r["date_time"] == "2026-06-09 06:00")
        self.assertEqual(fail_run["status"], "FAIL")
        self.assertEqual(fail_run["part_number"], "TF80418")
        self.assertFalse(fail_run["is_zip"])
        
        # Verify steps inside the fail run
        steps = fail_run["steps"]
        self.assertTrue(len(steps) > 0)
        
        # Verify R88 failed
        r88_step = next(s for s in steps if s.get("name") == "R88")
        self.assertEqual(r88_step["result"], "FAIL")
        self.assertEqual(r88_step["measured"], "20.50 Ohms")
        
        # Verify section header is parsed
        verify_section = next(s for s in steps if s.get("name") == "Verify Critical Components" and s.get("type") == "section")
        self.assertEqual(verify_section["type"], "section")

        # Verify run content for the pg2 run (serial 099301)
        pg2_run = next(r for r in runs if r["serial"] == "099301")
        self.assertEqual(pg2_run["status"], "FAIL")
        self.assertEqual(pg2_run["part_number"], "TF80418")
        
        pg2_steps = pg2_run["steps"]
        self.assertTrue(len(pg2_steps) > 0)
        
        firmware_test = next(s for s in pg2_steps if s.get("name") == "Firmware Voltage Regulation Test")
        self.assertEqual(firmware_test["result"], "FAIL")
        self.assertEqual(firmware_test["low_limit"], "---N/A---")
        self.assertEqual(firmware_test["high_limit"], "---N/A---")
        self.assertEqual(firmware_test["expected"], "---N/A---")
        self.assertEqual(firmware_test["measured"], "Time: 4:19")

        # Verify pg4 steps are parsed (PASS step)
        motion_led_step = next(s for s in steps if s.get("name") == "MOTION LED(DS11) Energized")
        self.assertEqual(motion_led_step["result"], "PASS")
        self.assertEqual(motion_led_step["measured"], "Energized")

        # Verify pg4 steps are parsed (FAIL step)
        vpi1_off_step = next(s for s in steps if s.get("name") == "VPI 1 OFF")
        self.assertEqual(vpi1_off_step["result"], "FAIL")
        self.assertEqual(vpi1_off_step["measured"], "Energized")

        # Verify pg4 section header is parsed
        vital_input_section = next(s for s in steps if s.get("name") == "Vital Input Circuit Test")
        self.assertEqual(vital_input_section["type"], "section")

    def test_case_insensitive_csv_parsing(self):
        csv_data = [
            ",Low Limit,High Limit,Expected,Measured,Result,",
            "R58,812.625 Ohms,837.375 Ohms,825.00 Ohms,826.52 Ohms,   Fail   ,",
            "R59,812.625 Ohms,837.375 Ohms,825.00 Ohms,823.67 Ohms,PASSED,",
            "R88,43.200 Ohms,47.200 Ohms,45.20 Ohms,20.50 Ohms,   failed   ,"
        ]
        res = parse_csv_rows(csv_data)
        self.assertEqual(len(res), 3)
        self.assertEqual(res[0]["name"], "R58")
        self.assertEqual(res[0]["result"], "FAIL")
        self.assertEqual(res[1]["name"], "R59")
        self.assertEqual(res[1]["result"], "PASS")
        self.assertEqual(res[2]["name"], "R88")
        self.assertEqual(res[2]["result"], "FAIL")

    def test_page_sorting_and_multi_page_extraction(self):
        import tempfile
        import shutil
        
        # Create a temp directory
        temp_dir = tempfile.mkdtemp()
        try:
            # Create files: pg2, pg3, pg1 (out of order, to test sorting)
            pg2_content = [
                ["Step Page 2", "1", "2", "3", "4", "FAIL"]
            ]
            pg3_content = [
                ["Step Page 3", "1", "2", "3", "4", "PASS"]
            ]
            pg1_content = [
                ["Step Page 1", "1", "2", "3", "4", "PASS"]
            ]
            
            # Write files
            for pg_num, content in [(2, pg2_content), (3, pg3_content), (1, pg1_content)]:
                filepath = os.path.join(temp_dir, f"Siemens_80418_099301_06032026_0100_FAIL_pg{pg_num}.csv")
                with open(filepath, "w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerows(content)
                    
            # Test read_all_loose_csvs on pg3 file
            pg3_path = os.path.join(temp_dir, "Siemens_80418_099301_06032026_0100_FAIL_pg3.csv")
            all_lines = read_all_loose_csvs(pg3_path)
            
            # Should have read 3 files
            self.assertEqual(len(all_lines), 3)
            
            # Parse all steps
            steps = []
            for line_set in all_lines:
                steps.extend(parse_csv_rows(line_set))
                
            # Verify correct order and content
            self.assertEqual(len(steps), 3)
            self.assertEqual(steps[0]["name"], "Step Page 1")
            self.assertEqual(steps[0]["result"], "PASS")
            self.assertEqual(steps[1]["name"], "Step Page 2")
            self.assertEqual(steps[1]["result"], "FAIL")
            self.assertEqual(steps[2]["name"], "Step Page 3")
            self.assertEqual(steps[2]["result"], "PASS")
            
        finally:
            shutil.rmtree(temp_dir)

    def test_generate_barcode_pg4(self):
        from app import Api
        api = Api()
        
        run_path = os.path.join("mock_data", "TF80418", "Tuesday_June 09_2026", "Siemens_80418_099257_06092026_0600_FAIL")
        
        result = api.generate_barcode(run_path, is_zip=False, serial="099257", date_time="2026-06-09 06:00")
        self.assertNotIn("error", result)
        text = result["text"]
        
        # Verify both pg3 and pg4 failures are present in the barcode text
        self.assertIn("R88=20.50 Ohms[43.200 Ohms-47.200 Ohms] Expected:45.20 Ohms FAIL", text)
        self.assertIn("VPI 1 OFF=Energized Expected:De-Energized ***FAIL***", text)

    def test_generate_barcode_pg2(self):
        from app import Api
        api = Api()
        
        run_path = os.path.join("mock_data", "TF80418", "Wednesday_June 10_2026", "Siemens_80418_099301_06032026_0100_FAIL")
        
        result = api.generate_barcode(run_path, is_zip=False, serial="099301", date_time="2026-06-03 01:00")
        self.assertNotIn("error", result)
        text = result["text"]
        
        # Verify pg2 failure is present in the barcode text (without Expected: and without limits)
        self.assertIn("Firmware Voltage Regulation Test=Time: 4:19 ***FAIL***", text)

if __name__ == "__main__":
    unittest.main()
