    # Subcommand: deduplicate
    dedup_p = subparsers.add_parser("deduplicate", help="Detect and move duplicate notes to Trash folder")
    dedup_p.add_argument("--dry-run", action="store_true", help="Report duplicates without moving")