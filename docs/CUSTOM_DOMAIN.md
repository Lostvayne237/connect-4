# Custom domain for CSCI 312 · Flo + Vlad

Suggested names (all include course + both names):

| Domain | Notes |
| --- | --- |
| **`csci312-flo-vlad.xyz`** | Short, clear, usually cheap |
| **`flo-vlad-csci312.online`** | Also fine if `.xyz` is taken |
| **`csci312flovlad.xyz`** | No hyphens |
| **`csci312-flo-vlad-project.com`** | Longer; use if you want “project” in the host |

Pick one and buy it at [Porkbun](https://porkbun.com), [Namecheap](https://www.namecheap.com), or [Cloudflare Registrar](https://www.cloudflare.com/products/registrar/). `.xyz` / `.online` is usually a few dollars for a year.

## 1. Tell GitHub the domain

After you buy it (example: `csci312-flo-vlad.xyz`):

1. Open https://github.com/Lostvayne237/connect-4/settings/pages  
2. Under **Custom domain**, type the domain → **Save**  
3. Wait for DNS check (can take a few minutes to 48h)  
4. Enable **Enforce HTTPS** once GitHub shows the domain as verified  

Or from this repo (replace the name):

```bash
# write the Pages CNAME file
echo 'csci312-flo-vlad.xyz' > docs/CNAME
git add docs/CNAME
git commit -m "Set custom domain for GitHub Pages"
git push

# also set it on the Pages API
gh api -X PUT repos/Lostvayne237/connect-4/pages \
  --input - <<'EOF'
{
  "cname": "csci312-flo-vlad.xyz",
  "source": { "branch": "main", "path": "/docs" }
}
EOF
```

If you use the Actions workflow (recommended), keep `build_type` as workflow in the UI; the important part is the **Custom domain** field + `docs/CNAME`.

## 2. DNS at your registrar

### Apex domain (`csci312-flo-vlad.xyz`)

Add these **A** records (GitHub Pages IPs):

| Type | Host | Value |
| --- | --- | --- |
| A | `@` | `185.199.108.153` |
| A | `@` | `185.199.109.153` |
| A | `@` | `185.199.110.153` |
| A | `@` | `185.199.111.153` |

Optional www:

| Type | Host | Value |
| --- | --- | --- |
| CNAME | `www` | `lostvayne237.github.io` |

### Subdomain only (e.g. `project.csci312-flo-vlad.xyz`)

| Type | Host | Value |
| --- | --- | --- |
| CNAME | `project` | `lostvayne237.github.io` |

Then set the custom domain in GitHub to that full hostname (`project.csci312-flo-vlad.xyz`).

## 3. Check it

```bash
dig +short csci312-flo-vlad.xyz
# should show the 185.199.* addresses (apex)
# or lostvayne237.github.io for a CNAME subdomain

curl -I https://csci312-flo-vlad.xyz
```

Until DNS propagates, the free URL still works:

https://lostvayne237.github.io/connect-4/
