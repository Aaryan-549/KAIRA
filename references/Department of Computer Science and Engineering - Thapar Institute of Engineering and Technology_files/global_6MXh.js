$(document).ready(function() {

    function loading_show() { $('#modelLoad').removeClass('hide'); }

    function loading_hide() { $('#modelLoad').addClass('hide'); }

    $.validator.addMethod("alphaRegex", function(value, element) {
        return this.optional(element) || /^[a-zA-Z ]+$/i.test(value);
    }, "It must contain only letters.");
    /*	$.validator.addMethod('filesize', function(value, element, param) {
            return this.optional(element) || (element.files[0].size <= param) 
        });*/
    $.validator.addMethod("myEmail", function(value, elecountry_pcodement) {
        return this.optional(element) || (/^[a-z0-9]+([-._][a-z0-9]+)*@([a-z0-9]+(-[a-z0-9]+)*\.)+[a-z]{2,4}$/.test(value) && /^(?=.{1,64}@.{4,64}$)(?=.{6,100}$).*/.test(value));
    }, 'Please enter valid email address.');

    $.validator.addMethod("checkemailcandi", function(value, element) {
        var cemail = $('input#txtemail').val();
        /* 		alert(cemail); */
        return $.validator.methods.remote.call(this, value, element, {
            url: rootDir+"emailchk.php",
            data: {
                email: cemail
            }
        });
    }, "Email already exists. <a href='forgotpassword.php'>Click here</a> to reset your password.");

    /*** Register Form validation ***/
    if ($('form#registerform').length > '0') {


        $('form#registerform').validate({
            rules: {
                firstname: {
                    required: true,
                    alphaRegex: true,
                    normalizer: function(value) {
                        return $.trim($(this).val());
                    }
                },
                lastname: {
                    alphaRegex: true,
                },
                country_pcode: {
                    required: true

                },
                txtmobile: {
                    required: true,
                    digits: true,
                    minlength: 10,
                    maxlength: 13
                },
                txtemail: {
                    required: true,
                    email: true,
                   // checkemailcandi: true
                },
                prgmtype: {
                    required: true
                },
                prgmapplied: {
                    required: true
                },
                pro_optn: {
                    required: {
                        depends: function() {
                            return $("select[name='prgmapplied']").val() == 'B.E./ B.Tech (4-Years)';
                        }
                    }
                },
                elgblechk: {
                    required: {
                        depends: function() {
                            return $("select[name='prgmapplied']").val() == 'B.E./ B.Tech (4-Years)';
                        }
                    }

                }

            },
            messages: {
                firstname: {
                    required: 'Enter your first name',
                    alphaRegex: 'First name must contain only letters'
                },
                lastname: {
                    alphaRegex: 'Last name must contain only letters'
                },
                country_pcode: {
                    required: 'Please select country code'

                },
                txtmobile: {
                    required: 'Enter your mobile number',
                    digits: 'Mobile number should be nuOTPmeric',
                    minlength: 'Mobile number must be 10-13 digits long',
                    maxlength: 'Mobile number must be 10-13 digits long'
                },
                txtemail: {
                    required: 'Enter your email ID',
                    email: 'Enter a valid email ID',
                    checkemailcandi: "Email already exists. <a href='forgotpassword.php'>Click here</a> to reset your password"
                },
                prgmtype: {
                    required: 'Select a programme type'
                },
                prgmapplied: {
                    required: 'Select a programme'
                },
                pro_optn: {
                    required: 'Select qualifying exam'
                },
                elgblechk: {
                    required: 'Please confirm that you are a Foreign National/ NRI candidate'
                }
            },
            submitHandler: function(form) {
               // $('form#registerform, form#registerform submit').attr("disabled", "true");
                $(".gif-loader").show();
                //alert(rootDir);
               // $('#registerform').submit();
                    $.ajax({
                        url: rootDir+"registerform.php", 
                        type: "POST",             
                        data: $('#registerform').serialize(),
                        cache: false,             
                        processData: false,  
                        success: function(data) {                 
                        var res = data.split('|');
                     // console.log(res[0]);
                      /* console.log(data);
                        alert(res[0]);  
                         alert(res[1]);*/ 
                        if(res[0] == 'success'){
                           $("#register-error").html();   
                                $("#submitform").css("display", "none");
                                $("#register-error").css("display", "none");
                                $("#firstname").prop("disabled", true); 
                                $("#lastname").prop("disabled", true);
                                $("#country_code").prop("disabled", true);
                                $("#txtmobile").prop("disabled", true);
                                $("#txtemail").prop("disabled", true);
                                $("#prgmapplied").prop("disabled", true);
                                $("#pro_optn").prop("disabled", true);
                                $("#prgmtype").prop("disabled", true);
                                $("#otpid").css("display", "block");
                                $(".gif-loader").hide();
                                // window.location.href = "/thankyou";
                               $("#otpid").html(res[1]);
                          // $("#register-success").html();   
                        }else if(res[0] == 'successnri'){
                        // $("#registerid").html();
                        $("#register-error").html();    
                                $("#registerid").css("display", "none");
                                $("#register-error").css("display", "none");
                                $("#otpid").css("display", "block");
                                window.location.href = "/thankyou";
                             // $("#otpid").html(res[1]);
                          // $("#register-success").html();   
                        } else if(res[0] == 'errors') {
                            $(".gif-loader").hide();
                            $("#register-error").css("display", "block");
                                // var t='<div id="errorclose" class="error-close-btn errorhide" onclick="errorclose();"><i class="fa fa-times" aria-hidden="true"></i></div>';
                                $("#register-error").html(res[1]);
                        
                        $("#register-success").css("display", "none");
                        $("#register-success").html(); 
                        }                       
                    },
                    beforeSend: function() {
                       // $('input#submit6').attr('disabled', 'disabled');
                    }    
                        
                    });

            }
        });
    }


    /*** Register Form validation Ends ***/
    /*** Register Form validation ***/
    if ($('form#otpverify').length > '0') {
        $('form#otpverify').validate({
            rules: {
                  otp: {
                    required: true,
                    digits: true,
                    minlength: 5,
                    maxlength: 7,
                }
            },
            messages: {
                
                otp: {
                    required: 'Enter OTP Number.',
                    digits: 'OTP no. should be numeric',
                    minlength: 'OTP no. must be 5-7 digits',
                    maxlength: 'OTP no. must be 5-7 digits'
                }
            },
            submitHandler: function() {
                //alert('dasd');
                $('form#otpverify, form#otpverify submit').attr("disabled", "true");
                $(".gif-loader1").show();
                        $.ajax({
                        url: rootDir+"otpverify.php", 
                        type: "POST",             
                        data: $('#otpverify').serialize(),
                        cache: false,             
                        processData: false,  
                        success: function(data) {                 
                        var res = data.split('|');
                        if(res[0] == 'success'){

                         $("#register-error").css("display", "none");   
                        $(".gif-loader1").hide();
                        $("#registerid").html();    
                        $("#registerid").css("display", "none");
                        $("#otpid").css("display", "block");
                          window.location.href = "/thankyou";
                        /* $("#otpid").html(res[1]);*/
                          // $("#register-success").html();   
                        } else {
                          $(".gif-loader1").hide();
                            $("#register-error").css("display", "block");
                                // var t='<div id="errorclose" class="error-close-btn errorhide" onclick="errorclose();"><i class="fa fa-times" aria-hidden="true"></i></div>';
                                $("#register-error").html(data);
                         //alert(data);
                        $("#register-success").css("display", "none");
                        $("#register-success").html(); 
                        }                       
                    },
                    beforeSend: function() {
                       // $('input#submit6').attr('disabled', 'disabled');
                    }    
                        
                    });

            }
        });
    }
  
     $(".captchlogin button").click(function() {
        var ms, data, uid;
          uid = $('#ukid').val();
          alert(uid);
        $.post(rootDir+"smsotp.php", //Required URL of the page on server
            {
                uidk: uid
            },
            function(response, status) { // Required Callback Function
                $(".div2").hide();
                $("#div1").html(response);

            });
    });

    /*** Change JEE Details Form validation ***/
    if ($("form#chnagejeescr").length > 0) {


        $(function() {

            $('input#jee_physics').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee_chemistry').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee_mathematics').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee_marks').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });

            $('input#jee2_physics').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee2_chemistry').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee2_mathematics').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
            $('input#jee2_marks').on('input', function() {
                this.value = this.value.match(/\d{0,2}(\.\d{0,9})?/)[0];
            });
        });
        var isChecked;
        $('#jee_jan').change(function() {
            if ($(this).is(":checked")) {
                document.getElementById('jee1').style.display = 'block';
                document.getElementById('jeeopt').style.display = 'none';
                // isCheckedjan=true;
            } else {
                isChecked = $('#jee_apr:checked').val() ? true : false;
                $("#jee_number").val("");
                $("#jee_marks").val("");
                $("#jee_application").val("");
                document.getElementById('jee1').style.display = 'none';

                if (isChecked == true) {
                    document.getElementById('jeeopt').style.display = 'none';
                } else {
                    document.getElementById('jeeopt').style.display = 'block';
                }

                //  isCheckedjan=false; 
            }

        });
        $('#jee_apr').change(function() {
            if ($(this).is(":checked")) {
                document.getElementById('jee2').style.display = 'block';
                document.getElementById('jeeopt').style.display = 'none';
                //  var isCheckedapr=true;
            } else {
                isChecked = $('#jee_jan:checked').val() ? true : false;
                $("#jee2_number").val("");
                $("#jee2_marks").val("");
                $("#jee2_application").val("");
                document.getElementById('jee2').style.display = 'none';
                if (isChecked == true) {
                    document.getElementById('jeeopt').style.display = 'none';
                } else {
                    document.getElementById('jeeopt').style.display = 'block';
                }
                //var isCheckedapr=false;
            }
        });

        $("#chnagejeescr").validate({
            rules: {
                'date_of_birth': {
                    required: true,
                    date: true
                },
                'jee_jan': {
                    require_from_group: [1, ".send"]
                },
                'jee_apr': {
                    require_from_group: [1, ".send"]
                },
                'jee_number': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    alphanumeric: true,
                    minlength: 10,
                    maxlength: 10
                },
                'jee_application': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 12,
                    maxlength: 12
                },
                'jee_physics': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee_chemistry': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee_mathematics': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee_marks': {
                    required: {
                        depends: function() {
                            if ($("input#jee_jan").is(":checked") && $("input[name='jee_jan_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee2_number': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    alphanumeric: true,
                    minlength: 10,
                    maxlength: 10
                },
                'jee2_application': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 12,
                    maxlength: 12
                },
                'jee2_physics': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee2_chemistry': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee2_mathematics': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee2_marks': {
                    required: {
                        depends: function() {
                            if ($("input#jee_apr").is(":checked") && $("input[name='jee_april_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    min: 1,
                    max: 99.9999999
                },
                'jee_score_card': {
                    accept: "image/jpg,image/jpeg,image/png,image/gif,application/pdf"
                },
                'jee2_score_card': {
                    accept: "image/jpg,image/jpeg,image/png,image/gif,application/pdf"

                }
            },
            messages: {
                'date_of_birth': {
                    required: "Please provide your Date of Birth"
                },
                'jee_jan': {
                    require_from_group: 'Please select at least one JEE exam to proceed?'
                },
                'jee_apr': {
                    require_from_group: 'Please select at least one JEE exam to proceed?'
                },
                'jee_number': {
                    required: "Enter JEE roll no.",
                },
                'jee_application': {
                    required: "Enter JEE application no.",
                    digits: 'JEE application no. should be numeric',
                    minlength: 'JEE application no. must be 12 digits long',
                    maxlength: 'JEE application no. must be 12 digits long'
                },
                'jee_physics': {
                    required: 'JEE(Main)-Jan-2019 Physics percentile score',

                },
                'jee_chemistry': {
                    required: 'JEE(Main)-Jan-2019 Chemistry percentile score',
                },
                'jee_mathematics': {
                    required: 'JEE(Main)-Jan-2019 Mathematics Percentile score',

                },
                'jee_marks': {
                    required: 'JEE(Main)-Jan-2019 Total Percentile score',
                },
                'jee2_number': {
                    required: "Enter JEE roll no.",
                },
                'jee2_application': {
                    required: "Enter JEE application no.",
                    digits: 'JEE application no. should be numeric',
                    minlength: 'JEE application no. must be 12 digits long',
                    maxlength: 'JEE application no. must be 12 digits long'
                },
                'jee2_physics': {
                    required: 'JEE(Main)-Apr-2019 Physics percentile score',

                },
                'jee2_chemistry': {
                    required: 'JEE(Main)-Apr-2019 Chemistry percentile score',
                },
                'jee2_mathematics': {
                    required: 'JEE(Main)-Apr-2019 Mathematics Percentile score',

                },
                'jee2_marks': {
                    required: 'JEE(Main)-Apr-2019 Total Percentile score',
                },
                'jee_score_card': {
                    accept: 'File format not supported use any of these: JPEG|JPG|PNG|GIF|PDF'

                },
                'jee2_score_card': {
                    accept: 'File format not supported use any of these: JPEG|JPG|PNG|GIF|PDF'

                }
            }
        });
    }
    /*** Change JEE Details Form validation Ends ***/

    /*** Change NEET Details Form validation ***/
    if ($("form#chnageneetscr").length > 0) {
        $("#chnageneetscr").validate({
            rules: {
                'neet_number': {
                    required: true,
                    digits: true,
                    minlength: 8,
                    maxlength: 10
                },
                'neet_application': {
                    required: true,
                    digits: true,
                    minlength: 12,
                    maxlength: 12
                }
            },
            messages: {
                'neet_number': {
                    required: "Enter NEET roll no.",
                    digits: 'NEET roll no. should be numeric',
                    minlength: 'NEET roll no. must be minimum 8 digits long',
                    maxlength: 'NEET roll no. must be maximum 10 digits long'
                },
                'neet_application': {
                    required: "Enter NEET application no.",
                    digits: 'NEET application no. should be numeric',
                    minlength: 'NEET application no. must be 12 digits long',
                    maxlength: 'NEET application no. must be 12 digits long'
                }
            }
        });
    }
    /*** Change NEET Details Form validation Ends ***/
    /*** Add more option for Professional Experience ***/
    if ($("form#twformupdate").length > 0) {
        $("#twformupdate").validate({
            rules: {
                'tw_physics_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_physics_total_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_chemistry_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_chemistry_total_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_mathematics_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_mathematics_total_marks': {
                    required: {
                        depends: function() {
                            if ($("input[name='XII_mandatory']").val() == '1') {
                                return true;
                            }
                        }
                    },
                    digits: true,
                    minlength: 2,
                    maxlength: 5
                },
                'tw_mark_sheet': {
                    accept: "image/jpg,image/jpeg,image/png,image/gif,application/pdf"
                }
            },
            messages: {
                'tw_physics_marks': {
                    required: "Enter physics marks.",
                    digits: 'Physics marks. should be numeric',
                    minlength: 'Physics. must be minimum 2 digits long',
                    maxlength: 'Physics. must be maximum 5 digits long'
                },
                'tw_physics_total_marks': {
                    required: "Enter physics total marks.",
                    digits: 'Physics total marks. should be numeric',
                    minlength: 'Physics. must be minimum 2 digits long',
                    maxlength: 'Physics. must be maximum 5 digits long'
                },
                'tw_chemistry_marks': {
                    required: "Enter chemistry marks.",
                    digits: 'Physics marks. should be numeric',
                    minlength: 'Physics. must be minimum 2 digits long',
                    maxlength: 'Physics. must be maximum 5 digits long'
                },
                'tw_chemistry_total_marks': {
                    required: "Enter chemistry total marks.",
                    digits: 'Chemistry total marks. should be numeric',
                    minlength: 'Chemistry. must be minimum 2 digits long',
                    maxlength: 'Chemistry. must be maximum 5 digits long'
                },
                'tw_mathematics_marks': {
                    required: "Enter Mathematics marks.",
                    digits: 'Mathematics marks. should be numeric',
                    minlength: 'Mathematics. must be minimum 2 digits long',
                    maxlength: 'Mathematics. must be maximum 5 digits long'
                },
                'tw_mathematics_total_marks': {
                    required: "Enter Mathematics total marks.",
                    digits: 'Mathematics total marks. should be numeric',
                    minlength: 'Mathematics. must be minimum 2 digits long',
                    maxlength: 'Mathematics. must be maximum 5 digits long'
                },
                'tw_mark_sheet': {
                    accept: 'File format not supported use any of these: JPEG|JPG|PNG|GIF|PDF'

                }
            }
        });
    }
    $("#addmoreprofexp").click(function(e) {
        var divpCtr = 2;
        var prodivln = $("div.profexpcls").length;
        var prodivcnt = prodivln + 1;
        var newDiv = $("div#profexpdiv1").clone();

        $(newDiv)
            .appendTo($("div#profexpdiv1").parent()) //Append to Parent
            .attr("id", "profexpdiv" + prodivcnt);

        $(newDiv).find("input#tw_other_subject")
            .attr("id", "tw_other_subject" + prodivcnt) //Change ID 
            .val("");

        $(newDiv).find("input#tw_other_marks")
            .attr("id", "tw_other_marks" + prodivcnt) //Change ID
            .val("");
        $(newDiv).find("input#tw_other_total_marks")
            .attr("id", "tw_other_total_marks" + prodivcnt) //Change ID
            .val("");




        $(newDiv).find("input#pro_job_resp")
            .attr("id", "pro_job_resp" + prodivcnt)
            .val("");
        $(newDiv).find("a#expriance_div_delete1")
            .attr("id", "expriance_div_delete" + divpCtr) //Change ID
            .css({ "display": "block" }) //Change display
            .click(function(e) {
                if (confirm("Are you sure you want to remove it?")) {
                    e.preventDefault();
                    $(this).parent().parent().remove();
                } else {
                    return false;
                }
            });

    });

    if ($("#category").length > 0) {
        $("#category").change(function() {
            var val = $("#category").val();
            if (val != "NRI") {
                $("#provisional_admission").val("");
                $("#provisional_paid").val("");
                $("#provisional_number").val("");
                $("#provisional_nopaidid").val("");
            }
        });
    }


    //validation for Numbers/ Digits
    if ($("input#tw_computers_total_marks,input#tw_computers_marks,input#tw_biology_total_marks,input#tw_biology_marks,input#tw_physics_marks,input#tw_physics_total_marks,input#tw_chemistry_marks,input#tw_chemistry_total_marks,input#tw_mathematics_marks,input#tw_mathematics_total_marks,input#mobile_number, input#parent_mobile_number, input#adhar_number, input#family_annual_income, input#dd_name,input#gate_all_india_rank,input#usrphone,input#jee_application,input#jee2_application,input#neet_number,input#neet_application,input#fam_annual_income,input#gate_rank").length > 0) {
        $("input#tw_computers_total_marks,input#tw_computers_marks,input#tw_biology_total_marks,input#tw_biology_marks,input#tw_physics_marks,input#tw_physics_total_marks,input#tw_chemistry_marks,input#tw_chemistry_total_marks,input#tw_mathematics_marks,input#tw_mathematics_total_marks,input#mobile_number, input#parent_mobile_number, input#adhar_number, input#family_annual_income, input#dd_name,input#gate_all_india_rank,input#usrphone,input#jee_application,input#jee2_application,input#neet_number,input#neet_application,input#fam_annual_income,input#gate_rank").keypress(function(e) {
            var code = e.keyCode ? e.keyCode : e.charCode;
            if ((code >= 48 && code <= 57) || (code >= 37 && code <= 40) || code == 8 || code == 9) { // 0- 9 and backspace
            } else {
                e.preventDefault();
                return false;
            }
        });
    }

    //validation for Gate Score code
    if ($("input#gate_score").length > 0) {
        $("input#gate_score").keypress(function(e) {
            var code = e.keyCode ? e.keyCode : e.charCode;
            if ((code >= 48 && code <= 57) || (code >= 37 && code <= 40) || code == 8 || code == 9 || code == 46) { // 0- 9 and backspace
            } else {
                e.preventDefault();
                return false;
            }
        });
    }

    //validation for pin code
    if ($("input#curr_rollno_thapar").length > 0) {
        $("input#curr_rollno_thapar").keypress(function(e) {
            var code = e.keyCode ? e.keyCode : e.charCode;
            if ((code >= 48 && code <= 57) || (code >= 37 && code <= 40) || code == 8 || code == 9) { // 0- 9 and backspace
            } else {
                e.preventDefault();
                return false;
            }
        });
    }

    /*if ($("input#permanent_postal_code, input#present_postal_code, input#curr_rollno_thapar").length > 0) {
            $("input#permanent_postal_code, input#present_postal_code, input#curr_rollno_thapar").keypress(function (e) {
                var code = e.keyCode ? e.keyCode : e.charCode;
                if ((code >= 48 && code <= 57) || (code >= 37 && code <= 40) || code == 8 || code == 9) { // 0- 9 and backspace
                } else {
                    e.preventDefault();
                    return false;
                }
            });
        }
    */
    if (jQuery("input#txtmobile").length > 0) {
        jQuery("input#txtmobile").keypress(function(e) {
            var code = e.keyCode ? e.keyCode : e.charCode;
            var value = jQuery(this).val();
            if ((code >= 48 && code <= 57) || (code >= 37 && code <= 40) || code == 8 || code == 9) { // 0- 9 and backspace
            } else {
                e.preventDefault();
                return false;
            }
        });
    }


    /*** Query Form ***/
    if ($('form#queryform').length > '0') {
        $('form#queryform').validate({
            rules: {
                uname: {
                    required: {
                        depends: function() {
                            $(this).val($.trim($(this).val()));
                            return true;
                        }
                    },
                    alphaRegex: true,
                },
                txtmobile: {
                    required: true,
                    digits: true,
                    minlength: 10,
                    maxlength: 13
                },
                txtemail: {
                    required: {
                        depends: function() {
                            $(this).val($.trim($(this).val()));
                            return true;
                        }
                    },
                    email: true
                }
            },
            messages: {
                uname: {
                    required: 'Please enter your name',
                    alphaRegex: 'It must contain only letters.'
                },
                txtmobile: {
                    required: 'Please enter your mobile number',
                    digits: 'Mobile number should be numeric',
                    minlength: 'Mobile number must be 10-13 digits long',
                    maxlength: 'Mobile number must be 10-13 digits long'
                },
                txtemail: {
                    required: 'Please enter your email address',
                    email: 'Please enter a valid email address'
                }
            }
        });
    }

    /*validation for on payment pages*/
    if ($("#payment_step").length > 0) {

        if ($("#paymentdd").attr('checked', 'checked')) {
            $("#demand-draft").show();
            $("#onlinepayment").hide();
        }

        $("#paymentonline").click(function() {
            $("#demand-draft").hide();
            $("#onlinepayment").show();
        });

        $("#paymentdd").click(function() {
            $("#demand-draft").show();
            $("#onlinepayment").hide();
        });

        $("#btnpaymentoneline").click(function() {
            $("#demand-draft").hide();
            if ($("#paymentonline").attr('checked', 'checked')) {
                var payuForm = document.forms.payuForm;
                payuForm.submit();
            }
        });

        //payment form
        $('form#payment_step').validate({
            rules: {
                dd_date: {
                    required: true
                },
                dd_no: {
                    required: true,
                    digit: true,
                    min: 6,
                    max: 6

                },
                dd_amount: {
                    required: true
                },
                bank_name: {
                    required: true
                }
            },
            messages: {
                dd_date: {
                    required: 'Please enter the date of demand draft'
                },
                dd_no: {
                    required: 'Please enter demand draft no.',
                    digits: 'Demand draft no. should be numeric',
                    min: 'Demand draft no. must be 6 digit long',
                    max: 'Demand draft no. must be 6 digit long'
                },
                dd_amount: {
                    required: 'Please enter demand draft amount'
                },
                bank_name: {
                    required: 'Please enter name of the bank'
                }
            }
        });

    }

    //select country default india in all application form
    if ($("#permanent_country").length > 0) {
        var country = $("#permanent_country").val();
        if (country == "") {
            $("#permanent_country").val("India");
            $("#selpermanentstate").show();
            $("#inppermanentstate").hide();
        } else if (country == "India") {
            $("#inppermanentstate").hide();
            $("#selpermanentstate").show();

            var sel_state = $("#permanent_state").val();
            if (sel_state != "") {
                $("#permanent_state").val(sel_state)
            }

        } else if (country != "India") {
            $("#selpermanentstate").hide();
            $("#inppermanentstate").show();
        }
    }

    //select country default india in all application form
    if ($("#present_country").length > 0) {
        var country = $("#present_country").val();
        if (country == "") {
            $("#present_country").val("India");
            $("#selpresentstate").show();
            $("#inppresentstate").hide();
        } else if (country == "India") {
            $("#selpresentstate").show();
            $("#inppresentstate").hide();
            var sel_state = $("#present_state").val();
            if (sel_state != "") {
                $("#present_state").val(sel_state)
            }
        } else if (country != "India") {
            $("#selpresentstate").hide();
            $("#inppresentstate").show();
        }
    }


    //Btech Preferences change
    if ($('form#preferbebtech').length > '0') {
        $('select[name*="apply_program_name"]').change(function() {
            // start by setting everything to enabled
            $('select[name*="apply_program_name"] option').attr('disabled', false);

            // loop each select and set the selected value to disabled in all other selects
            $('select[name*="apply_program_name"]').each(function() {
                var $this = $(this);
                $('select[name*="apply_program_name"]').not($this).find('option').each(function() {
                    if ($(this).attr('value') == $this.val())
                        $(this).attr('disabled', true);
                });
            });

            var depid = $(this).attr('rel');
            var deptopen = parseInt(depid) + parseInt(1);
            if (deptopen != "") {
                $('#apply_program_name' + deptopen).removeAttr('disabled');
            }
        });
    }
    //Btech Preferences change Ends


    
    

});




var dval = 0;

/*function fetchProgram(proapp_id, protype_index) {

    $("#" + proapp_id).html("");
    var option_str = document.getElementById(proapp_id);
    console.log(option_str);
   var x, i = 1;
    protype_index++;
    var proapp_arr = s_a[protype_index].split("|");
    var chk = 0;
    chk = dval;

    option_str.options[0] = new Option('Select a Programme', '');
    for (x in proapp_arr) {
        option_str.options[i] = new Option(proapp_arr[x], proapp_arr[x]);
        if ((chk - i) > 0) {
            option_str.options[chk] = null;
            chk--;
        }
        dval = i;
        i++;
    }
}*/
function fetchProgram(proapp_id, protype_index,depid) {
/*alert(protype_index);

alert(depid);*/
    $("#" + proapp_id).html("");
    var option_str = document.getElementById(proapp_id);
   console.log(option_str);
   var x, i = 0;
    //protype_index++;
   // var proapp_arr = s_a[protype_index].split("|");
    var chk = 0;
    chk = dval;

    option_str.options[0] = new Option('Select a Programme', '');
    if(protype_index=='Undergraduate'){
       // alert(protype_index);
       // option_str.options[1] = new Option('B.E./ B.Tech (4-Years)','B.E./ B.Tech (4-Years)');
      //option_str.options[1] = new Option('Bachelor of Engineering (BE) Lateral Entry (3-Years)','Bachelor of Engineering (BE) Lateral Entry (3-Years)');
    }
  if(protype_index=='Postgraduate'){
        if(depid=='21' || depid=='23' || depid=='22' || depid=='45' || depid=='18' || depid=='17' || depid=='16'|| depid=='18'|| depid=='48'){
       i++;
        //option_str.options[i] = new Option('Master of Engineering (ME) (2-Years)/Master of Technology (MTech) (2-Years)','Master of Engineering (ME) (2-Years)/Master of Technology (MTech) (2-Years)'); 

        }
        if(depid=='21'){
        i++;
        //option_str.options[i] = new Option('Master of Computer Applications (MCA) (3-Years)/Master of Computer Applications (MCA) Lateral Entry (2-Years)','Master of Computer Applications (MCA) (3-Years)/Master of Computer Applications (MCA) Lateral Entry (2-Years)');
        } 
        if(depid=='46' || depid=='48' || depid=='50' || depid=='59' || depid=='49'){
          i++;
        //option_str.options[i] = new Option('Master of Science (M Sc) (2-Years)','Master of Science (M Sc) (2-Years)');
        }
        if(depid=='12'){
              i++;
        //option_str.options[i] = new Option('Master of Arts (MA) (2-Years)','Master of Arts (MA) (2-Years)');
        }
    } 
  if(protype_index=='Doctorate'){
     option_str.options[1] = new Option('Doctor of Philosophy (PhD)','Doctor of Philosophy (PhD)');
    
    }
    /*for (x in proapp_arr) {
        option_str.options[i] = new Option(proapp_arr[x], proapp_arr[x]);
        if ((chk - i) > 0) {
            option_str.options[chk] = null;
            chk--;
        }
        dval = i;
        i++;
    }*/
}
function updateOtp( parentENumber, cb_func ){

   var ms, data, uid;
          uid = $('#ukid').val();
          ms = $('#txtmobile').val();
         //  alert(uid+'--'+ms);
        $.post(rootDir+"smsotp.php", //Required URL of the page on server
            {
                uidk: uid, mobiel: ms
            },
            function(response, status) { 
            alert(response);
            // Required Callback Function
                $("#otp-message").html(response);

            });
}

function beligib(val) {
    if (val == "B.E./ B.Tech (4-Years)") {
        document.getElementById('belgbl').style.display = 'block';
    } else {
        document.getElementById('belgbl').style.display = 'none';
    }
}

function fetchpro(val) {
    if (val == "Undergraduate)") {
        document.getElementById('belgbl').style.display = 'block';
    } else {
        document.getElementById('belgbl').style.display = 'none';
    }
}