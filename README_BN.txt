মোল্লা স্মার্ট ফাইল & প্রিন্ট — Render Free Hosting পরীক্ষামূলক প্যাকেজ

এই প্যাকেজে Flask অ্যাপের app.py, লগইন, ড্যাশবোর্ড, কাস্টমার আপলোড, QR কোড, ফাইল ডাউনলোড/দেখা/প্রিন্ট, স্ট্যাটাস এবং ডিলিট সুবিধা আছে।

GitHub-এ আপলোড:
1. ZIP Extract করুন।
2. Extract করা ফোল্ডারের ভেতরের সব ফাইল/ফোল্ডার (app.py, render.yaml, Procfile, requirements.txt, templates, static) Repository-র root-এ আপলোড করুন।
3. README.md নয়, Blueprint Path হিসেবে render.yaml দিন।

Render Free Deploy:
1. Render Dashboard > New > Blueprint > GitHub Repository নির্বাচন করুন।
2. Blueprint Path: render.yaml; Branch: main।
3. Render-এ যদি পেইড প্ল্যান বা কার্ড চায়, Cancel করুন। এই ফাইলের render.yaml Free web service নির্ধারণ করে।
4. Blueprint review-তে plan free দেখা উচিত। তারপর Apply/Deploy করুন।
5. Deploy হলে Render-এর তৈরি URL (https://....onrender.com) কপি করুন। Service > Environment-এ PUBLIC_BASE_URL হিসেবে ওই URL বসিয়ে Save করুন।
6. Environment-এ ADMIN_PASSWORD এবং UPLOAD_CODE auto-generate হবে। ADMIN_PASSWORD-ই admin লগইনের পাসওয়ার্ড। এগুলো কাউকে দেবেন না।
7. Dashboard খুলুন: https://আপনার-সার্ভিস.onrender.com/login ; username admin, password Render Environment-এর ADMIN_PASSWORD।
8. Dashboard থেকে QR ডাউনলোড/প্রিন্ট করুন।

গুরুত্বপূর্ণ Free Hosting সীমাবদ্ধতা:
- Render Free service idle হলে spin down হতে পারে এবং জেগে উঠতে সময় লাগতে পারে।
- Free service-এ persistent disk নেই। তাই আপলোড করা ফাইল ও SQLite ডাটাবেস restart, redeploy বা instance পরিবর্তনে হারিয়ে যেতে পারে। বাস্তব দোকানের স্থায়ী ফাইল সংরক্ষণের জন্য এটি উপযুক্ত নয়।
- এই সংস্করণে ডাটা /tmp-এ রাখা হয়, যাতে persistent disk না থাকলেও অ্যাপ চালু হয়; এটি স্থায়ী স্টোরেজ নয়। গুরুত্বপূর্ণ কাস্টমার ফাইলের একমাত্র কপি হিসেবে ব্যবহার করবেন না।
- সর্বোচ্চ আপলোড 50MB; প্রয়োজন হলে MAX_UPLOAD_MB environment variable বদলান।
- QR upload link যার কাছে থাকবে, সে ফাইল পাঠাতে পারবে। QR সীমিতভাবে বিতরণ করুন।
- Print/দেখুন বাটন ফাইল ব্রাউজারে খোলে; সেখান থেকে ব্রাউজারের Print ব্যবহার করতে হবে। ক্লাউড সার্ভার সরাসরি দোকানের প্রিন্টারে প্রিন্ট পাঠাতে পারে না।
- এই ZIP নিজে থেকে deploy হয় না; GitHub ও Render-এ আপনার অনুমোদন প্রয়োজন।
