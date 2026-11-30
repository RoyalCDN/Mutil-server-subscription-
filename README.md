# JVC Multi-Server Subscription

ប្រព័ន្ធនេះប្រមូល VLESS/VMess/Trojan/SS links ពី Subscription URL ច្រើន ហើយបញ្ចេញជា URL តែមួយសម្រាប់ V2BOX។

## មុនចាប់ផ្ដើម
- ត្រូវមានសិទ្ធិប្រើប្រាស់ Subscription URL ពី Supplier។
- GitHub Actions សម្រាប់តេស្ត syntax/build check ប៉ុណ្ណោះ។ វាមិនមែនជា Server Hosting ទេ។
- ត្រូវ Deploy API ទៅ hosting ដែលគាំទ្រ Python/FastAPI (ឧ. Render) ដើម្បីឲ្យ Subscription URL អាចដំណើរការ 24/7។
- Database SQLite ក្នុង hosting free tier អាចបាត់ទិន្នន័យពេល redeploy/restart។ ប្រើ persistent disk ឬ PostgreSQL សម្រាប់ production។
- បច្ចុប្បន្ននេះគ្រាន់តែប្រមូល links មិនមែនបង្កើត VPN server ឬលក់ bandwidth ទេ។

## Deploy
1. បង្កើត GitHub repository ថ្មី ហើយ upload project ទាំងអស់។
2. Deploy repository នេះទៅ Render ជា Web Service ឬ hosting Python ផ្សេងទៀត។
3. កំណត់ Environment Variables:
   - `ADMIN_TOKEN`: secret ខ្លាំង និងមិនចែករំលែក។
   - `PUBLIC_BASE_URL`: URL HTTPS ពិតប្រាកដរបស់ service ឧ. `https://your-app.onrender.com`
   - `DB_PATH`: `data.db` (បើមាន persistent disk សូមដាក់ path លើ disk)
4. បើប្រើ Render អាចយក `render.yaml` ជា Blueprint ហើយបញ្ចូល `PUBLIC_BASE_URL` ក្នុង dashboard។
5. បើក domain របស់ app ហើយដាក់ Admin Token នៅទំព័រដើម។

## របៀបប្រើ
1. Admin Login ដោយ `ADMIN_TOKEN`។
2. បន្ថែម source URL ដែលអ្នកមានសិទ្ធិប្រើ។ URL ត្រូវ HTTPS និងអាចចូលបានពី server។
3. បង្កើត Subscription ដោយជ្រើស Free ឬ Premium។
4. ចម្លង URL `/sub/TOKEN` ទៅ V2BOX > Add Subscription។
5. អ្នកអាចបន្ថែម source ច្រើន។ ប្រព័ន្ធនឹង fetch, decode, remove exact duplicates ហើយ encode ជា Base64 មួយ។

## GitHub Actions
Workflow `.github/workflows/deploy.yml` រត់ compile check ពេល push ទៅ `main`។ វាមិន deploy ទៅ hosting ដោយស្វ័យប្រវត្តិទេ។

## សុវត្ថិភាព និងដែនកំណត់
- កុំដាក់ supplier URL ឬ admin token ក្នុង public frontend/repository។
- កុំបញ្ចូល URL ដែលគ្មានការអនុញ្ញាត។
- Subscription URL ជា bearer token: អ្នកណាមាន URL អាចប្រើវាបាន។ កុំ post ជាសាធារណៈ។
- Source fetch បដិសេធ HTTP និង private/local IP; redirects ត្រូវបានបិទ។
- មុខងារនេះមិនទាន់មាន user accounts, payment, expiration enforcement, traffic accounting, rate limiting ឬ device limits។
- `Subscription-Userinfo` បច្ចុប្បន្នជាតម្លៃ placeholder; កុំប្រើវាដើម្បីអះអាងថាមានការគិត data/expiry ពិតប្រាកដ។
