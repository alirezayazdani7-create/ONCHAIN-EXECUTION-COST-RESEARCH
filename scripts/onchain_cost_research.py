#!/usr/bin/env python3
"""Read-only Ethereum DEX execution-cost snapshot: pool fees, gas receipts and Uniswap V3 quotes."""
import argparse, json, time
from datetime import datetime, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen

API="https://api.geckoterminal.com/api/v2"
LLAMA="https://coins.llama.fi"
RPC="https://ethereum-rpc.publicnode.com"
QUOTER_V2="0x61fFE014bA17989E743c5F6cB21bF9697530B21e"

def http_json(url, payload=None, retries=3):
    body=None if payload is None else json.dumps(payload).encode()
    headers={"Accept":"application/json","User-Agent":"onchain-execution-cost-research/0.2"}
    if body is not None: headers["Content-Type"]="application/json"
    for attempt in range(retries+1):
        req=Request(url,data=body,headers=headers,method="POST" if body is not None else "GET")
        try:
            with urlopen(req,timeout=30) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            if exc.code in (429,500,502,503,504) and attempt<retries:
                wait=number(exc.headers.get("Retry-After")) or min(3*(attempt+1),15)
                time.sleep(wait); continue
            raise RuntimeError(f"HTTP {exc.code} for {url}") from exc
        except (URLError,TimeoutError,json.JSONDecodeError) as exc:
            if attempt<retries:
                time.sleep(min(2*(attempt+1),8)); continue
            raise RuntimeError(f"{type(exc).__name__} for {url}: {exc}") from exc
    raise RuntimeError("request retries exhausted")

def number(value):
    if value is None or value=="": return None
    try: return float(value)
    except (TypeError,ValueError): return None

def rpc(method,params):
    result=http_json(RPC,{"jsonrpc":"2.0","id":1,"method":method,"params":params})
    if result.get("error"): raise RuntimeError(f"RPC {method}: {result['error']}")
    return result.get("result")

def eth_call(to,data,block_tag):
    return rpc("eth_call",[{"to":to,"data":data},block_tag])

def words(hexdata):
    raw=hexdata[2:] if hexdata.startswith("0x") else hexdata
    return [int(raw[i:i+64],16) for i in range(0,len(raw),64) if len(raw[i:i+64])==64]

def address_word(value):
    raw=value[2:] if value.startswith("0x") else value
    return "0x"+raw[-40:]

def pad_address(value): return value.lower().replace("0x","").rjust(64,"0")
def pad_uint(value): return format(int(value),"064x")

def pool_record(item):
    a=item.get("attributes") or {}; rel=item.get("relationships") or {}
    return {"pool_address":a.get("address"),"pool_name":a.get("name"),
      "pool_fee_percentage":number(a.get("pool_fee_percentage")),
      "volume_usd_24h":number((a.get("volume_usd") or {}).get("h24")),
      "reserve_in_usd":number(a.get("reserve_in_usd")),
      "dex":(rel.get("dex") or {}).get("data",{}).get("id")}

def trade_record(item):
    a=item.get("attributes") or {}
    return {"tx_hash":a.get("tx_hash"),"block_timestamp":a.get("block_timestamp"),
      "kind":a.get("kind"),"volume_in_usd":number(a.get("volume_in_usd")),
      "price_from_in_usd":number(a.get("price_from_in_usd")),
      "price_to_in_usd":number(a.get("price_to_in_usd")),
      "price_impact_percentage":number(a.get("price_impact_percentage")),
      "tx_from_address":a.get("tx_from_address")}

def unix_time(value):
    return int(datetime.fromisoformat(value.replace("Z","+00:00")).timestamp())

def llama_price(endpoint):
    data=http_json(endpoint); coins=data.get("coins") or {}
    if not coins: return None
    item=next(iter(coins.values()))
    return {"price_usd":number(item.get("price")),"price_timestamp":item.get("timestamp"),
      "price_source":"DefiLlama coins API"}

def tx_gas_record(tx_hash,timestamp,volume_usd):
    try:
        receipt=rpc("eth_getTransactionReceipt",[tx_hash])
        if not receipt: return {"tx_hash":tx_hash,"status":"receipt_not_found"}
        gas_used=int(receipt["gasUsed"],16)
        effective=int(receipt.get("effectiveGasPrice") or "0x0",16)
        gas_eth=gas_used*effective/1e18
        price=llama_price(f"{LLAMA}/prices/historical/{timestamp}/coingecko:ethereum")
        eth_usd=price.get("price_usd") if price else None
        gas_usd=gas_eth*eth_usd if eth_usd is not None else None
        return {"tx_hash":tx_hash,"status":"success" if receipt.get("status")=="0x1" else "failed",
          "block_number":int(receipt["blockNumber"],16),"gas_used":gas_used,
          "effective_gas_price_wei":effective,"gas_cost_eth":gas_eth,
          "eth_usd_at_tx":eth_usd,"eth_price_timestamp":price.get("price_timestamp") if price else None,
          "gas_cost_usd":gas_usd,"trade_notional_usd_proxy":volume_usd,
          "gas_bps_vs_trade_notional_proxy":(gas_usd/volume_usd*10000 if gas_usd is not None and volume_usd else None),
          "gas_price_source":"Ethereum transaction receipt",
          "usd_conversion_source":"DefiLlama historical ETH price"}
    except Exception as exc:
        return {"tx_hash":tx_hash,"status":"error","error":str(exc)}

def token_meta(pool_address,block_tag):
    token0=address_word(eth_call(pool_address,"0x0dfe1681",block_tag))
    token1=address_word(eth_call(pool_address,"0xd21220a7",block_tag))
    fee=words(eth_call(pool_address,"0xddca3f43",block_tag))[0]
    sqrt_price=words(eth_call(pool_address,"0x3850c7bd",block_tag))[0]
    dec0=words(eth_call(token0,"0x313ce567",block_tag))[0]
    dec1=words(eth_call(token1,"0x313ce567",block_tag))[0]
    return {"token0":token0,"token1":token1,"decimals0":dec0,"decimals1":dec1,
      "fee_tier":fee,"sqrt_price_x96":sqrt_price}

def current_token_prices(tokens):
    ids=",".join("ethereum:"+t.lower() for t in tokens)
    data=http_json(f"{LLAMA}/prices/current/{quote(ids,safe=':,')}")
    result={}
    for token in tokens:
        key="ethereum:"+token.lower()
        result[token.lower()]=number((data.get("coins") or {}).get(key,{}).get("price"))
    return result

def quote_one(token_in,token_out,amount_in,fee,block_tag):
    calldata="0xc6a5026a"+pad_address(token_in)+pad_address(token_out)+pad_uint(amount_in)+pad_uint(fee)+pad_uint(0)
    values=words(eth_call(QUOTER_V2,calldata,block_tag))
    if len(values)<4: raise RuntimeError("Unexpected QuoterV2 return data")
    return {"amount_out_raw":values[0],"sqrt_price_after_x96":values[1],
      "initialized_ticks_crossed":values[2],"quoter_gas_estimate":values[3]}

def slippage_quotes(meta,prices,notionals,block_tag):
    out=[]; t0,t1=meta["token0"],meta["token1"]
    d0,d1=meta["decimals0"],meta["decimals1"]; sqrt=meta["sqrt_price_x96"]
    spot_raw=(sqrt*sqrt)/(2**192); spot_human=spot_raw*(10**d0)/(10**d1)
    p0,p1=prices.get(t0.lower()),prices.get(t1.lower())
    if not p0 or not p1: return [{"status":"missing_token_usd_price"}]
    directions=[(t0,t1,d0,d1,p0,p1,spot_human),(t1,t0,d1,d0,p1,p0,1/spot_human)]
    for tin,tout,din,dout,pin,pout,ratio in directions:
        for usd in notionals:
            try:
                amount_human=usd/pin; amount_raw=int(round(amount_human*(10**din)))
                q=quote_one(tin,tout,amount_raw,meta["fee_tier"],block_tag)
                out_human=q["amount_out_raw"]/(10**dout)
                spot_out=amount_human*ratio
                fee_adjusted_spot=spot_out*(1-meta["fee_tier"]/1_000_000)
                impact=(1-out_human/fee_adjusted_spot)*10000 if fee_adjusted_spot else None
                shortfall=(1-out_human/spot_out)*10000 if spot_out else None
                out.append({"status":"success","notional_usd":usd,"token_in":tin,"token_out":tout,
                  "amount_in":amount_human,"amount_out":out_human,
                  "spot_expected_out_before_fee":spot_out,"spot_expected_out_after_pool_fee":fee_adjusted_spot,
                  "price_impact_bps_ex_fee":impact,"total_shortfall_bps_including_pool_fee":shortfall,
                  "pool_fee_tier":meta["fee_tier"],"quoter_gas_estimate":q["quoter_gas_estimate"],
                  "initialized_ticks_crossed":q["initialized_ticks_crossed"]})
            except Exception as exc:
                out.append({"status":"error","notional_usd":usd,"token_in":tin,"token_out":tout,"error":str(exc)})
    return out

def collect(network="eth",dex="uniswap_v3",pool_count=2,trade_count=10,pause=1.0,notionals=None):
    notionals=notionals or [100,500,1000]
    endpoint=f"{API}/networks/{quote(network)}/dexes/{quote(dex)}/pools?sort=h24_volume_usd_desc&page=1"
    selected=(http_json(endpoint).get("data") or [])[:pool_count]
    pools=[]; tx_map={}
    for item in selected:
        record=pool_record(item); address=record.get("pool_address"); trades=[]
        if address:
            if pause: time.sleep(pause)
            trade_url=f"{API}/networks/{quote(network)}/pools/{quote(address,safe='')}/trades?page=1"
            try: trades=[trade_record(x) for x in (http_json(trade_url).get("data") or [])[:trade_count]]
            except RuntimeError as exc: record["trade_collection_error"]=str(exc)
        record["network"]=network; record["observed_trade_count"]=len(trades); record["trades"]=trades
        for trade in trades:
            tx=trade.get("tx_hash")
            if tx:
                existing=tx_map.get(tx)
                if existing is None or (trade.get("volume_in_usd") or 0)>(existing.get("volume_in_usd") or 0):
                    tx_map[tx]={"timestamp":unix_time(trade["block_timestamp"]),"volume_in_usd":trade.get("volume_in_usd")}
        pools.append(record)

    gas_records=[]
    for tx_hash,info in tx_map.items():
        gas_records.append(tx_gas_record(tx_hash,info["timestamp"],info["volume_in_usd"]))
        if pause: time.sleep(min(pause,1.0))

    block_tag=rpc("eth_blockNumber",[])
    for pool in pools:
        address=pool.get("pool_address")
        if not address: continue
        try:
            meta=token_meta(address,block_tag)
            prices=current_token_prices([meta["token0"],meta["token1"]])
            pool["onchain_pool_state"]={"token0":meta["token0"],"token1":meta["token1"],
              "decimals0":meta["decimals0"],"decimals1":meta["decimals1"],
              "fee_tier":meta["fee_tier"],"quote_block":int(block_tag,16)}
            pool["token_prices_usd"]=prices
            pool["fixed_notional_quotes"]=slippage_quotes(meta,prices,notionals,block_tag)
        except Exception as exc: pool["quote_collection_error"]=str(exc)

    successful=[x for x in gas_records if x.get("status") in ("success","failed")]
    converted=[x for x in successful if x.get("gas_cost_usd") is not None]
    tx_notional=sum(x.get("trade_notional_usd_proxy") or 0 for x in successful)
    gas_total=sum(x["gas_cost_usd"] for x in converted)
    quote_rows=[q for p in pools for q in p.get("fixed_notional_quotes",[]) if q.get("status")=="success"]
    return {"schema_version":"2.0","collected_at_utc":datetime.now(timezone.utc).isoformat(),
      "network":network,"dex":dex,"source":"GeckoTerminal + Ethereum PublicNode RPC + DefiLlama",
      "source_endpoint":endpoint,"selection":"top pools by 24h USD volume on selected DEX",
      "requested_pool_count":pool_count,"returned_pool_count":len(pools),
      "requested_trades_per_pool":trade_count,"observed_trade_count":sum(p["observed_trade_count"] for p in pools),
      "unique_transaction_count":len(tx_map),"gas_receipt_success_count":len(successful),
      "gas_usd_conversion_coverage":len(converted),
      "gas_cost_usd_total_unique_transactions":gas_total if len(converted)==len(successful) and successful else None,
      "gas_bps_vs_sampled_tx_notional_proxy":gas_total/tx_notional*10000 if tx_notional and len(converted)==len(successful) and successful else None,
      "gas_transactions":gas_records,"fixed_notional_quote_count":len(quote_rows),
      "fixed_notional_usd":notionals,"cost_components":{
        "pool_swap_fee":"on-chain pool fee tier",
        "spread":None,"price_impact_slippage":"current-block QuoterV2 simulations; ex-fee impact estimated against spot",
        "gas":"unique transaction receipts × effectiveGasPrice; USD converted with historical ETH price",
        "mev":None},
      "limitations":["Sample is limited to the selected DEX and highest-volume pools.",
        "Gas is transaction-level and may include routing or other actions; per-pool attribution is not exact.",
        "Gas bps uses the largest observed pool-trade notional per unique transaction as a notional proxy.",
        "Fixed-notional quotes are current-state simulations, not historical realized slippage.",
        "Ex-fee price impact is estimated against spot at the quote block and excludes the pool fee tier.",
        "Token USD prices use DefiLlama current prices; historical gas conversion uses DefiLlama historical ETH prices.",
        "MEV is not inferred without separate attribution evidence."],
      "quote_block":int(block_tag,16),"pools":pools}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network",default="eth"); p.add_argument("--dex",default="uniswap_v3")
    p.add_argument("--pools",type=int,default=2); p.add_argument("--trades",type=int,default=10)
    p.add_argument("--pause",type=float,default=1.0); p.add_argument("--notionals",default="100,500,1000")
    p.add_argument("--output",default="reports/latest.json"); a=p.parse_args()
    notionals=[float(x) for x in a.notionals.split(",") if x]
    if a.pools<1 or a.trades<0 or a.pause<0 or not notionals or any(x<=0 for x in notionals):
        p.error("positive notionals required; --pools >= 1; --trades and --pause >= 0")
    report=collect(a.network,a.dex,a.pools,a.trades,a.pause,notionals)
    out=Path(a.output); out.parent.mkdir(parents=True,exist_ok=True)
    out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    print(json.dumps({"output":str(out),"pools":report["returned_pool_count"],
      "trades":report["observed_trade_count"],"unique_txs":report["unique_transaction_count"],
      "gas_receipts":report["gas_receipt_success_count"],"gas_usd_coverage":report["gas_usd_conversion_coverage"],
      "gas_usd_total":report["gas_cost_usd_total_unique_transactions"],
      "gas_bps_proxy":report["gas_bps_vs_sampled_tx_notional_proxy"],
      "successful_quotes":report["fixed_notional_quote_count"],"quote_block":report["quote_block"]},indent=2))

if __name__=="__main__": main()
