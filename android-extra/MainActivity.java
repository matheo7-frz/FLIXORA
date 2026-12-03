package com.math0235.flixora;

import android.os.Bundle;
import com.getcapacitor.BridgeActivity;

public class MainActivity extends BridgeActivity {
    @Override
    public void onCreate(Bundle savedInstanceState) {
        registerPlugin(MiseAJourPlugin.class);
        super.onCreate(savedInstanceState);
    }
}
