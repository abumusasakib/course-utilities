
    elif args.command == "deduplicate":
        all_notes = client.list_notes()
        folders = {f["id"]: f.get("name") for f in client.list_folders()}
        trash_id = next((fid for fid, name in folders.items() if name.lower() == "trash"), None)
        title_groups = {}
        for n in all_notes:
            t = n.get("title", "").strip()
            if not t:
                continue
            title_groups.setdefault(t, []).append(n)
        
        dup_count = 0
        for title, group in title_groups.items():
            if len(group) > 1:
                dup_count += len(group) - 1
                print(f"Duplicate found for '{title}': {len(group)} instances")
                # Keep the first note (or one with folder_id), trash the others
                target = next((x for x in group if x.get("folder_id") and x.get("folder_id") != trash_id), group[0])
                for item in group:
                    if item["id"] == target["id"]:
                        print(f"  [KEEP]  {item['id']} (rev {item.get('rev', 1)})")
                    else:
                        print(f"  [TRASH] {item['id']} (rev {item.get('rev', 1)})")
                        if not args.dry_run and trash_id:
                            try:
                                client.organize_note(item["id"], item.get("rev", 1), folder_id=trash_id)
                                print(f"    Moved {item['id']} to Trash")
                            except Exception as e:
                                print(f"    Failed to move {item['id']}: {e}")
        if dup_count == 0:
            print("No duplicates detected.")
        else:
            print(f"Processed {dup_count} duplicate note(s).")