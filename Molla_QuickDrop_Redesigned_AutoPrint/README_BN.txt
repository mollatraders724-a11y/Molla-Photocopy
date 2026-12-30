মোল্লা QuickDrop — Dashboard Redesign + Approval-based Auto Print

এই সংস্করণে আছে:
- নতুন responsive Bengali admin dashboard
- customer upload link এবং QR code
- upload হলে ফাইল "অনুমোদনের অপেক্ষায়" থাকে
- admin Preview করে "অনুমোদন ও প্রিন্ট" দিলে job queue-তে যায়
- Windows Print Agent অনুমোদিত কাজ নেয় এবং দোকানের default printer-এ পাঠায়
- print success / failure status dashboard-এ দেখা যায়

গুরুত্বপূর্ণ সীমাবদ্ধতা:
1) Render ক্লাউড সার্ভার দোকানের USB/Wi-Fi প্রিন্টারে সরাসরি প্রিন্ট করতে পারে না। দোকানের Windows PC চালু, ইন্টারনেটে যুক্ত এবং Print Agent চালু থাকতে হবে।
2) এই Agent-এর silent print সমর্থন PDF এবং সাধারণ image ফাইল (PNG/JPG/WEBP/BMP/GIF)। Word/Excel/PPT/TXT ফাইল আপলোড ও ডাউনলোড করা যাবে, কিন্তু এই সংস্করণের Agent সেগুলো silent-print করবে না। প্রয়োজনে আগে PDF-এ export করুন।
3) Print success মানে Windows print spooler-এ কাজ জমা হয়েছে; কাগজ বাস্তবে বেরিয়েছে তা প্রিন্টার/ড্রাইভার আলাদাভাবে নিশ্চিত করতে পারে না।
4) Auto print retry নিরাপদে নিজে থেকে করা হয়নি: Agent job claim করার পর PC/নেটওয়ার্ক বন্ধ হলে status "প্রিন্ট হচ্ছে" থাকতে পারে। Admin-কে যাচাই করে প্রয়োজনে Failed/অনুমোদন flow ব্যবহার করতে হবে; duplicate print এড়াতে এটি জরুরি।
5) আগের মতো DATA_DIR ডিফল্ট /tmp। Render Free-তে restart/redeploy হলে uploads ও SQLite হারাতে পারে। Production-এ persistent disk বা external object storage + managed database ব্যবহার করুন।

Render সেটআপ:
- ZIP extract করে সব ফাইল GitHub repository root-এ আপলোড/replace করুন।
- Render Blueprint redeploy করুন।
- Render Dashboard > Service > Environment-এ PRINT_AGENT_TOKEN auto-generated থাকবে। এটি কপি করে নিরাপদে রাখুন; কারও সঙ্গে শেয়ার করবেন না।
- ADMIN_PASSWORD-ও Environment থেকে নিন; ডিফল্ট password ব্যবহার করবেন না।
- PUBLIC_BASE_URL-এ Render service URL দিন।

দোকানের Windows PC:
1) Python 3.10+ এবং SumatraPDF ইনস্টল করুন।
2) PowerShell খুলে প্রজেক্ট ফোল্ডারে যান।
3) চালান: py -m pip install -r requirements-agent.txt
4) নিচের Environment variables নিজের মান দিয়ে সেট করুন:
   $env:QUICKDROP_URL="https://YOUR-SERVICE.onrender.com"
   $env:PRINT_AGENT_TOKEN="Render-এর PRINT_AGENT_TOKEN"
   # SumatraPDF অন্য জায়গায় থাকলে:
   $env:SUMATRA_PDF_EXE="C:\Program Files\SumatraPDF\SumatraPDF.exe"
5) Windows Settings > Printers & scanners-এ সঠিক প্রিন্টারকে Default করুন।
6) Agent চালান: py windows_print_agent.py
7) Agent চালু রেখে Dashboard থেকে একটি test PDF upload করে approve করুন।

ব্যবহার:
Customer upload -> Waiting for approval -> Admin Preview -> Approve & Print -> Agent -> Default printer -> Completed/Failed

Security:
- PRINT_AGENT_TOKEN একটি গোপন API credential; chat, screenshot বা public GitHub-এ প্রকাশ করবেন না।
- Render Environment-এ token বদলালে Windows Agent-এও নতুন token দিতে হবে।
- এই প্যাকেজ নিজে থেকে GitHub বা Render-এ deploy করে না; আপনার অনুমোদন প্রয়োজন।
