#pragma once
#include <Arduino.h>
#ifdef ESP8266
#include <bearssl/bearssl.h>
#else
#include <HTTPClient.h>
#include <mbedtls/md.h>
#endif

// Each signed answer is valid only for the poll that requested it.
String signature(const String& input) {
  unsigned char mac[32];
  const unsigned char *key=(const unsigned char*)PIT_KEY;
#ifdef ESP8266
  br_hmac_key_context k;
  br_hmac_context ctx;
  br_hmac_key_init(&k,&br_sha256_vtable,key,strlen(PIT_KEY));
  br_hmac_init(&ctx,&k,32);
  br_hmac_update(&ctx,input.c_str(),input.length());
  br_hmac_out(&ctx,mac);
#else
  if(mbedtls_md_hmac(mbedtls_md_info_from_type(MBEDTLS_MD_SHA256),key,strlen(PIT_KEY),
        (const unsigned char*)input.c_str(),input.length(),mac)) return "";
#endif
  char hex[65];
  for(int i=0;i<32;i++) sprintf(hex+2*i,"%02x",mac[i]);
  return String(hex);
}

bool hubOk = false;

bool permitPump(bool full,bool running,bool stopped,const char* board){
  hubOk = false;
  static String boot=String(random(0x7fffffff),HEX)+String(random(0x7fffffff),HEX);
  static unsigned long seq=0;
  if(WiFi.status()!=WL_CONNECTED || strlen(PIT_KEY)<32) return false;
  String frame=String(board)+","+boot+","+String(++seq)+","+String(int(full))+","+
               String(int(running))+","+String(int(stopped));
  WiFiClient client;
  HTTPClient http;
  unsigned long start=millis();
  http.setTimeout(650);
#ifdef ESP8266
  client.setTimeout(650);
#else
  http.setConnectTimeout(650);
#endif
  if(!http.begin(client,String("http://")+HUB_HOST+":"+HUB_PORT+"/node/pit")) return false;
  http.addHeader("X-Signature",signature(frame));
  int code=http.POST(frame);
  String answer=code==200 ? http.getString() : "";
  http.end();
  if (millis()-start>=900 || answer.length()!=64) return false;
  bool run = answer==signature(frame+",run");
  hubOk = run || answer==signature(frame+",stop");
  return run && !full && !stopped;
}
